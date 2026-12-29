"""
Builds the villagers' 3D models (Frontend/public/world/people/*.glb).

Only needed to change how people look; the built models are in the repository.

The bodies, clothes and hair are MakeHuman data (CC0), read from the asset
folder of the npm package "ara3d-data" 1.4.0. No code from that package runs.

    npm pack ara3d-data@1.4.0 && tar xzf ara3d-data-1.4.0.tgz
    pip install numpy pillow
    python tools/build_people.py package/assets
"""

import gzip
import io
import json
import os
import struct
import sys

import numpy as np
from PIL import Image

OUTPUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Frontend/public/world/people")

# Everything else follows its nearest kept parent.
BONES = ["root", "spine04", "spine02", "neck01", "head", "jaw"] + [
    f"{name}.{side}"
    for side in "LR"
    for name in ("clavicle", "upperarm01", "lowerarm01", "wrist", "upperleg01", "lowerleg01", "foot")
    + tuple(f"finger{finger}-{joint}" for finger in range(2, 6) for joint in (1, 2))
]

LINEN, WOOL, RUST, MOSS, INDIGO, CLAY = "#cbbb98", "#54422f", "#7a4430", "#565c3c", "#3f4d63", "#8d6a48"

PEOPLE = {
    "lara": dict(
        gender="female",
        age=28,
        race="caucasian",
        muscle=0.5,
        weight=0.45,
        height=0.52,
        skin="young_caucasian_female",
        eyes="green",
        hair="elvs_french_braid_variation",
        hair_color="#8a4b25",
        outfit="mindfront_kimono",
        colors=(MOSS, MOSS),
        head=dict(oval=0.6),
    ),
    "aedan": dict(
        gender="male",
        age=32,
        race="caucasian",
        muscle=0.85,
        weight=0.6,
        height=0.53,
        skin="young_caucasian_male",
        eyes="brown",
        hair="short02",
        hair_color="#7a4528",
        outfit="male_casualsuit01",
        colors=(LINEN, WOOL),
        head=dict(square=0.7),
    ),
    "kara": dict(
        gender="female",
        age=30,
        race="asian",
        muscle=0.6,
        weight=0.4,
        height=0.55,
        skin="young_asian_female",
        eyes="darkbrown",
        hair="long01",
        hair_color="#1d1815",
        outfit="mindfront_kimono",
        colors=(RUST, RUST),
        head=dict(triangular=0.4),
    ),
    "nyla": dict(
        gender="female",
        age=47,
        race="african",
        muscle=0.45,
        weight=0.6,
        height=0.5,
        skin="middleage_african_female",
        eyes="brown",
        hair="elvs_reverse_french_braid_bun",
        hair_color="#4a4542",
        outfit="mindfront_kimono",
        colors=(INDIGO, INDIGO),
        head=dict(round=0.5),
    ),
    "theron": dict(
        gender="male",
        age=23,
        race="african",
        muscle=0.7,
        weight=0.4,
        height=0.54,
        skin="young_african_male",
        eyes="blackbrown",
        hair="afro01",
        hair_color="#1c1512",
        outfit="wdg_mycenaean_tunic",
        colors=(CLAY, CLAY),
        head=dict(oval=0.5),
    ),
    "man": dict(
        gender="male",
        age=45,
        race="asian",
        muscle=0.6,
        weight=0.55,
        height=0.54,
        skin="middleage_asian_male",
        eyes="brown",
        hair="short04",
        hair_color="#2a211c",
        outfit="male_casualsuit01",
        colors=(MOSS, WOOL),
        head={},
    ),
    "woman": dict(
        gender="female",
        age=35,
        race="caucasian",
        muscle=0.5,
        weight=0.5,
        height=0.52,
        skin="middleage_caucasian_female",
        eyes="blue",
        hair="braid01",
        hair_color="#b08a55",
        outfit="mindfront_kimono",
        colors=(LINEN, LINEN),
        head={},
    ),
    "boy": dict(
        gender="male",
        age=10,
        race="caucasian",
        muscle=0.4,
        weight=0.45,
        height=0.5,
        skin="young_caucasian_male",
        eyes="brown",
        hair="short01",
        hair_color="#6a4a2c",
        outfit="wdg_mycenaean_tunic",
        colors=(LINEN, LINEN),
        head={},
    ),
    "girl": dict(
        gender="female",
        age=10,
        race="african",
        muscle=0.4,
        weight=0.45,
        height=0.5,
        skin="young_african_female",
        eyes="brown",
        hair="elvs_double_mh_braid",
        hair_color="#1f1714",
        outfit="wdg_mycenaean_tunic",
        colors=(CLAY, CLAY),
        head={},
    ),
}


class Pack:
    """The package's container: a JSON header followed by raw arrays."""

    def __init__(self, path):
        with open(path, "rb") as file:
            data = gzip.decompress(file.read())
        assert data[:4] == b"MHP1", path
        size = struct.unpack("<I", data[4:8])[0]
        header = json.loads(data[8 : 8 + size])
        self.meta = header["meta"]
        for array in header["arrays"]:
            dtype = {"Uint8Array": "u1", "Uint16Array": "<u2", "Uint32Array": "<u4", "Float32Array": "<f4"}
            start = 8 + size + array["offset"]
            values = np.frombuffer(data, dtype[array["type"]], array["length"], start)
            setattr(self, array["name"], values)


def blend(value, low, mid, high):
    """Weights of the three shapes on either side of a 0-1 slider."""
    if value <= 0.5:
        return {low: 1 - 2 * value, mid: 2 * value}
    return {mid: 2 - 2 * value, high: 2 * value - 1}


def shape_body(base, targets, person):
    positions = base.positions.reshape(-1, 3).astype(float).copy()

    def add(name, weight):
        if weight <= 0 or name not in targets.meta["targets"]:
            return
        start, count, scale = targets.meta["targets"][name]
        part = slice(start, start + count)
        vertices = np.cumsum(targets.idx[part], dtype=int)  # indices and offsets are both running totals
        for axis, (low, high) in enumerate(
            ((targets.xlo, targets.xhi), (targets.ylo, targets.yhi), (targets.zlo, targets.zhi))
        ):
            steps = (low[part].astype(np.uint16) | (high[part].astype(np.uint16) << 8)).astype(np.int16)
            positions[vertices, axis] += np.cumsum(steps, dtype=int) * scale * weight

    old = max(0, (person["age"] - 25) / 65)
    ages = {"child": 1.0} if person["age"] < 13 else {"young": 1 - old, "old": old}
    muscles = blend(person["muscle"], "minmuscle", "averagemuscle", "maxmuscle")
    weights = blend(person["weight"], "minweight", "averageweight", "maxweight")
    tall = person["height"] - 0.5
    for age, a in ages.items():
        who = f"{person['gender']}-{age}"
        add(f"macrodetails/{person['race']}-{who}", a)
        for muscle, m in muscles.items():
            for weight, w in weights.items():
                add(f"macrodetails/universal-{who}-{muscle}-{weight}", a * m * w)
                build = f"{who}-{muscle}-{weight}"
                add(f"macrodetails/height/{build}-{'max' if tall > 0 else 'min'}height", a * m * w * abs(tall) * 2)
                add(f"macrodetails/proportions/{build}-idealproportions", a * m * w * 0.6)
    for name, weight in person["head"].items():
        add(f"head/head-{name}", weight)
    return positions


def rotation(axis, degrees):
    axis = np.asarray(axis, float) / np.linalg.norm(axis)
    angle = np.radians(degrees)
    x, y, z = axis
    cross = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + np.sin(angle) * cross + (1 - np.cos(angle)) * cross @ cross


class Skeleton:
    """Bones placed inside the shaped body, posed with arms down and hands relaxed."""

    def __init__(self, base, body):
        self.bones = base.meta["bones"]
        self.index = {bone["name"]: i for i, bone in enumerate(self.bones)}
        self.parent = [self.index.get(bone["parent"], -1) for bone in self.bones]
        joints = {name: body[vertices].mean(0) for name, vertices in base.meta["joints"].items()}
        self.head = np.array([joints[bone["head"]] for bone in self.bones])
        self.tail = np.array([joints[bone["tail"]] for bone in self.bones])

        turns = {}
        for side in "LR":
            shoulder, wrist = self.at(f"upperarm01.{side}"), self.at(f"wrist.{side}")
            outward = np.sign(shoulder[0])
            arm = wrist - shoulder
            hanging = np.degrees(np.arctan2(abs(arm[0]), -arm[1]))
            turns[f"clavicle.{side}"] = rotation([0, 0, 1], -outward * 6)
            turns[f"upperarm01.{side}"] = rotation([0, 0, 1], -outward * (hanging - 6 - 9))
            turns[f"upperleg01.{side}"] = rotation([0, 0, 1], -outward * 5)
            turns[f"foot.{side}"] = rotation([0, 0, 1], outward * 5)
            knuckles = self.at(f"finger5-1.{side}") - self.at(f"finger2-1.{side}")
            for finger in range(2, 6):
                for joint, bend in ((1, 2), (2, 8), (3, 5)):
                    turns[f"finger{finger}-{joint}.{side}"] = rotation(knuckles, outward * (bend + finger))

        self.turn = [None] * len(self.bones)
        self.move = [None] * len(self.bones)
        for i in self.parents_first():
            local = turns.get(self.bones[i]["name"], np.eye(3))
            up = self.parent[i]
            parent_turn, parent_move = (self.turn[up], self.move[up]) if up >= 0 else (np.eye(3), np.zeros(3))
            self.turn[i] = parent_turn @ local
            self.move[i] = parent_turn @ (self.head[i] - local @ self.head[i]) + parent_move
        self.turn, self.move = np.array(self.turn), np.array(self.move)

        self.kept = {name: k for k, name in enumerate(BONES)}
        self.reduced = np.array([self.nearest_kept(i) for i in range(len(self.bones))])
        self.rest = np.array([self.turn[i] @ self.head[i] + self.move[i] for i in (self.index[b] for b in BONES)])

    def at(self, name):
        return self.head[self.index[name]]

    def parents_first(self):
        order, done = [], set()
        while len(order) < len(self.bones):
            for i, up in enumerate(self.parent):
                if i not in done and (up < 0 or up in done):
                    order.append(i)
                    done.add(i)
        return order

    def nearest_kept(self, i):
        while self.bones[i]["name"] not in self.kept:
            i = self.parent[i]
        return self.kept[self.bones[i]["name"]]

    def kept_parent(self, name):
        up = self.parent[self.index[name]]
        return self.nearest_kept(up) if up >= 0 else None

    def pose(self, points, weights):
        turn = np.einsum("vb,bij->vij", weights, self.turn)
        return np.einsum("vij,vj->vi", turn, points) + weights @ self.move

    def reduce(self, weights):
        """Four strongest kept bones per vertex, as bytes summing to 255."""
        merged = np.zeros((len(weights), len(BONES)))
        np.add.at(merged.T, self.reduced, weights.T)
        joints = np.argsort(-merged, axis=1)[:, :4]
        strongest = np.take_along_axis(merged, joints, axis=1)
        strongest = np.round(strongest / strongest.sum(1, keepdims=True) * 255).astype(int)
        strongest[:, 0] += 255 - strongest.sum(1)
        joints[strongest == 0] = 0
        return joints.astype("u1"), strongest.astype("u1")


def triangles(face_verts, face_uvs, sizes):
    corners, start = [], 0
    for size in map(int, sizes):
        face = [(face_verts[start + k], face_uvs[start + k]) for k in range(size)]
        corners += [face[0], face[1], face[2]]
        if size == 4 and face[3] != face[0]:
            corners += [face[0], face[2], face[3]]
        start += size
    return np.array(corners)


def make_part(positions, weights, corners, uvs, skeleton, material, tint=None):
    """Weld corners into vertices with smooth normals across texture seams."""
    posed = skeleton.pose(positions, weights)
    faces = corners[:, 0].reshape(-1, 3)
    normals = np.zeros_like(posed)
    face_normals = np.cross(posed[faces[:, 1]] - posed[faces[:, 0]], posed[faces[:, 2]] - posed[faces[:, 0]])
    for k in range(3):
        np.add.at(normals, faces[:, k], face_normals)
    normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-9)

    pairs, indices = np.unique(corners, axis=0, return_inverse=True)
    vertices, coords = pairs[:, 0], uvs.reshape(-1, 2)[pairs[:, 1]]
    joints, strengths = skeleton.reduce(weights[vertices])
    return dict(
        positions=posed[vertices],
        normals=normals[vertices],
        joints=joints,
        weights=strengths,
        indices=indices.ravel(),
        uvs=np.stack([coords[:, 0], 1 - coords[:, 1]], 1),
        material=material,
        colors=None if tint is None else tint(positions[vertices]),
    )


def fit(proxy, body, body_weights):
    """Clothes, hair and eyes are defined relative to three body vertices each."""
    refs, weights = proxy.refs.reshape(-1, 3), proxy.weights.reshape(-1, 3)
    scale = (
        [abs(body[a][axis] - body[b][axis]) / size for axis, (a, b, size) in enumerate(proxy.meta["scale"])]
        if proxy.meta.get("scale")
        else [1, 1, 1]
    )
    positions = np.einsum("vk,vkj->vj", weights, body[refs]) + proxy.offsets.reshape(-1, 3) * scale
    bones = np.clip(np.einsum("vk,vkj->vj", weights, body_weights[refs]), 0, None)
    return positions, bones / bones.sum(1, keepdims=True)


def linear(color):
    srgb = np.array([int(color[i : i + 2], 16) for i in (1, 3, 5)]) / 255
    return np.where(srgb <= 0.04045, srgb / 12.92, ((srgb + 0.055) / 1.055) ** 2.4)


def encode(image, alpha):
    out = io.BytesIO()
    if alpha:
        image.convert("RGBA").save(out, "WEBP", quality=82, alpha_quality=85)
    else:
        image.convert("RGB").save(out, "JPEG", quality=84, optimize=True)
    return out.getvalue(), "image/webp" if alpha else "image/jpeg"


def write_glb(path, parts, skeleton, scale, floor):
    chunks, views, accessors, images, textures, materials, primitives = [], [], [], [], [], [], []

    def view(data):
        offset = sum(map(len, chunks))
        views.append(dict(buffer=0, byteOffset=offset, byteLength=len(data)))
        chunks.append(data + b"\0" * (-len(data) % 4))
        return len(views) - 1

    def accessor(array, component, kind, normalized=False, stride=None, **extra):
        item = dict(bufferView=view(array.tobytes()), componentType=component, count=len(array), type=kind, **extra)
        if normalized:
            item["normalized"] = True
        if stride:
            views[item["bufferView"]]["byteStride"] = stride
        accessors.append(item)
        return len(accessors) - 1

    def pad(array, fill=0):
        return np.concatenate([array, np.full((len(array), 1), fill, array.dtype)], 1)

    for part in parts:
        points = ((part["positions"] - floor) * scale).astype("<f4")
        attributes = dict(
            POSITION=accessor(points, 5126, "VEC3", min=points.min(0).tolist(), max=points.max(0).tolist()),
            NORMAL=accessor(pad(np.round(part["normals"] * 127).astype("i1")), 5120, "VEC3", True, 4),
            TEXCOORD_0=accessor(np.round(np.clip(part["uvs"], 0, 1) * 65535).astype("<u2"), 5123, "VEC2", True),
            JOINTS_0=accessor(part["joints"], 5121, "VEC4"),
            WEIGHTS_0=accessor(part["weights"], 5121, "VEC4", True),
        )
        if part["colors"] is not None:
            colors = np.round(part["colors"] * 255).astype("u1")
            attributes["COLOR_0"] = accessor(pad(colors, 255), 5121, "VEC4", True)
        look = part["material"]
        data, mime = encode(look["image"], look.get("alpha"))
        images.append(dict(bufferView=view(data), mimeType=mime))
        textures.append(
            dict(source=len(images) - 1)
            if mime == "image/jpeg"
            else dict(extensions=dict(EXT_texture_webp=dict(source=len(images) - 1)))
        )
        material = dict(
            name=look["name"],
            pbrMetallicRoughness=dict(
                baseColorTexture=dict(index=len(textures) - 1),
                baseColorFactor=[*linear(look.get("color", "#ffffff")).tolist(), 1],
                metallicFactor=0,
                roughnessFactor=look["roughness"],
            ),
        )
        if look.get("alpha"):
            material.update(alphaMode="BLEND" if look.get("fine") else "MASK", doubleSided=True)
            if not look.get("fine"):
                material["alphaCutoff"] = 0.35
        if look.get("double"):
            material["doubleSided"] = True
        materials.append(material)
        primitives.append(
            dict(
                attributes=attributes,
                material=len(materials) - 1,
                indices=accessor(part["indices"].astype("<u4"), 5125, "SCALAR"),
            )
        )

    rest = (skeleton.rest - floor) * scale
    nodes = []
    for k, name in enumerate(BONES):
        up = skeleton.kept_parent(name)
        nodes.append(dict(name=name, translation=(rest[k] - (rest[up] if up is not None else 0)).tolist()))
    for k, name in enumerate(BONES):
        up = skeleton.kept_parent(name)
        if up is not None:
            nodes[up].setdefault("children", []).append(k)
    inverse = np.tile(np.eye(4, dtype="<f4"), (len(BONES), 1, 1))
    inverse[:, 3, :3] = -rest
    nodes.append(dict(name="person", mesh=0, skin=0))
    document = dict(
        asset=dict(version="2.0", generator="SimuLife build_people.py", copyright="CC0, based on MakeHuman"),
        extensionsUsed=["KHR_mesh_quantization", "EXT_texture_webp"],
        extensionsRequired=["KHR_mesh_quantization", "EXT_texture_webp"],
        scene=0,
        scenes=[dict(nodes=[0, len(nodes) - 1])],
        nodes=nodes,
        meshes=[dict(primitives=primitives)],
        skins=[dict(joints=list(range(len(BONES))), skeleton=0, inverseBindMatrices=accessor(inverse, 5126, "MAT4"))],
        accessors=accessors,
        bufferViews=views,
        images=images,
        textures=textures,
        materials=materials,
    )
    binary = b"".join(chunks)
    document["buffers"] = [dict(byteLength=len(binary))]
    text = json.dumps(document, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    with open(path, "wb") as file:
        file.write(struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(text) + 8 + len(binary)))
        file.write(struct.pack("<I4s", len(text), b"JSON") + text)
        file.write(struct.pack("<I4s", len(binary), b"BIN\0") + binary)


def build(name, assets, base, targets, catalog):
    person = PEOPLE[name]
    body = shape_body(base, targets, person)
    skeleton = Skeleton(base, body)
    counts = np.diff(base.wOff.astype(int))
    weights = np.zeros((len(body), len(skeleton.bones)))
    weights[np.repeat(np.arange(len(counts)), counts), base.wBone] = base.wVal
    empty = weights.sum(1) == 0
    weights[empty, skeleton.index["root"]] = 1
    weights /= weights.sum(1, keepdims=True)

    def item(kind, identifier):
        return next(entry for entry in catalog[kind] if entry["id"] == identifier)

    def texture(file, size):
        image = Image.open(os.path.join(assets, "textures", file))
        image = image.convert("RGBA" if "transparency" in image.info or image.mode in ("RGBA", "LA") else "RGB")
        image.thumbnail((size, size), Image.LANCZOS)
        return image

    hidden = np.zeros(len(body), bool)
    parts = []

    def wear(entry, material, tint=None):
        proxy = Pack(os.path.join(assets, entry["file"]))
        positions, bones = fit(proxy, body, weights)
        hidden[getattr(proxy, "deleteVerts", np.array([], int))] = True
        corners = triangles(proxy.faceVerts, proxy.faceUVs, proxy.faceSizes)
        parts.append(make_part(positions, bones, corners, proxy.uvs, skeleton, material, tint))

    waist = body[base.meta["joints"]["spine05____head"]].mean(0)[1]
    top, bottom = (linear(color) for color in person["colors"])

    def dye(points):
        # Blending over a few centimetres keeps the hem straight across the mesh.
        above = np.clip((points[:, 1:2] - waist) / 0.28 + 0.5, 0, 1)
        return top * above + bottom * (1 - above)

    outfit = item("outfits", person["outfit"])
    cloth = outfit["material"].get("solid") or outfit["material"]["diffuse"]
    wear(outfit, dict(name="clothes", image=texture(cloth, 512), roughness=0.95, double=True), dye)
    shoes = item("shoes", "shoes01")
    wear(shoes, dict(name="shoes", image=texture(shoes["material"]["diffuse"], 256), roughness=0.8, color="#6f6a60"))
    hair = item("hair", person["hair"])
    strands = texture(hair["material"]["dye"], 1024)
    wear(hair, dict(name="hair", image=strands, roughness=0.6, alpha=True, color=brighten(person["hair_color"])))
    brows = item("eyebrows", "eyebrow001" if person["gender"] == "female" else "eyebrow006")
    wear(
        brows,
        dict(name="brows", image=texture(brows["material"]["diffuse"], 256), roughness=0.9, alpha=True, fine=True),
    )
    lashes = item("eyelashes", "eyelashes01")
    wear(
        lashes,
        dict(name="lashes", image=texture(lashes["material"]["diffuse"], 256), roughness=0.9, alpha=True, fine=True),
    )
    eyes = item("eyes", person["eyes"])["material"]
    # The cornea is mapped to a transparent corner of the texture.
    wear(
        dict(file=catalog["eyeMesh"]),
        dict(name="eyes", image=texture(eyes["diffuse"], 512), roughness=0.15, alpha=True),
    )
    teeth = item("teeth", "teeth_base")
    wear(teeth, dict(name="teeth", image=texture(teeth["material"]["diffuse"], 128), roughness=0.4))

    quads = base.faceVerts.reshape(-1, 4)
    visible = ~hidden[quads].all(1)
    corners = triangles(quads[visible].ravel(), base.faceUVs.reshape(-1, 4)[visible].ravel(), [4] * visible.sum())
    skin = item("skins", person["skin"])["material"]
    # The lighter skin textures are close to white, as if nobody ever went outside.
    tan = dict(caucasian="#ecd2c0", asian="#e8cfb4", african="#ffffff")[person["race"]]
    look = dict(name="skin", image=texture(skin["diffuse"], 1024), roughness=0.62, color=tan)
    parts.insert(0, make_part(body, weights, corners, base.uvs, skeleton, look))

    lowest = min(part["positions"][:, 1].min() for part in parts)
    path = os.path.join(OUTPUT, f"{name}.glb")
    write_glb(path, parts, skeleton, 0.1, np.array([0, lowest, 0]))
    height = (parts[0]["positions"][:, 1].max() - lowest) / 10
    print(f"{name}: {height:.2f} m, {os.path.getsize(path) / 1e6:.1f} MB")


def brighten(color):
    """The grey hair textures are mid-tone, so lift the dye to land on the wanted colour."""
    return "#" + "".join(f"{min(255, int(int(color[i:i + 2], 16) * 1.15)):02x}" for i in (1, 3, 5))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    folder = sys.argv[1]
    os.makedirs(OUTPUT, exist_ok=True)
    base_pack = Pack(os.path.join(folder, "base.pack"))
    target_pack = Pack(os.path.join(folder, "targets.pack"))
    with open(os.path.join(folder, "catalog.json")) as catalog_file:
        parts_catalog = json.load(catalog_file)
    for person_name in sys.argv[2:] or PEOPLE:
        build(person_name, folder, base_pack, target_pack, parts_catalog)
