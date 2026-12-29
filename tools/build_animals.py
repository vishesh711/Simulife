"""
Builds the animals' 3D models (Frontend/public/world/animals/*.glb).

Only needed to change how animals look; the built models are in the repository.
Every animal is sculpted here from joints and thicknesses: a soft shape is laid around
the skeleton, turned into a mesh and tied to the bones. The page grows the fur.

    pip install numpy scikit-image
    python tools/build_animals.py [wolf bear ...]
"""

import json
import os
import struct
import sys

import numpy as np
from skimage.measure import marching_cubes

OUTPUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Frontend/public/world/animals")

# Animals stand on y = 0 and look along +z. Joints are (height, forward) in metres; legs also have a distance
# from the middle. `thick` holds radii. Colours are linear RGB.
ANIMALS = {
    "wolf": dict(
        pelvis=(0.66, -0.42), spine=(0.70, -0.14), chest=(0.67, 0.20), neck=(0.76, 0.38), head=(0.93, 0.56),
        nose=(0.875, 0.80), tail=[(0.69, -0.53), (0.50, -0.68), (0.27, -0.72)],
        front=(0.095, (0.66, 0.27), (0.45, 0.19), (0.22, 0.25), (0.045, 0.27), (0.025, 0.33)),
        hind=(0.095, (0.62, -0.42), (0.43, -0.29), (0.22, -0.50), (0.05, -0.45), (0.025, -0.37)),
        thick=dict(pelvis=0.115, spine=0.115, chest=0.155, neck=0.115, nape=0.095, skull=0.088, muzzle=(0.052, 0.034), tail=(0.04, 0.062, 0.02),
                   front=(0.075, 0.042, 0.028, 0.034), hind=(0.10, 0.055, 0.03, 0.036)),
        narrow=0.78, belly=0.02, ears=("pointed", 0.115, 0.05), eye=("#c8962e", 0.0145), claws=0.014, fur=(0.05, 0.009), voxel=0.018,
        coat=dict(back="#4a443d", side="#80766a", belly="#b7ac9b", legs="#96897a", face="#a59a8b", muzzle="#c9c0b2"),
    ),
    "bear": dict(
        pelvis=(0.92, -0.62), spine=(1.00, -0.2), chest=(0.95, 0.32), neck=(0.98, 0.60), head=(1.02, 0.86),
        nose=(0.93, 1.17), tail=[(0.92, -0.86), (0.88, -0.93), (0.84, -0.96)],
        front=(0.2, (0.92, 0.40), (0.60, 0.32), (0.27, 0.40), (0.06, 0.42), (0.04, 0.58)),
        hind=(0.2, (0.84, -0.60), (0.52, -0.44), (0.17, -0.66), (0.06, -0.62), (0.04, -0.42)),
        thick=dict(pelvis=0.31, spine=0.32, chest=0.33, neck=0.25, nape=0.19, skull=0.165, muzzle=(0.095, 0.058), tail=(0.06, 0.05, 0.03),
                   front=(0.18, 0.13, 0.095, 0.095), hind=(0.24, 0.15, 0.1, 0.1)),
        narrow=0.9, belly=0.06, hump=0.1, ears=("round", 0.075, 0.062), eye=("#3a1c0a", 0.018), claws=0.05, fur=(0.075, 0.018), voxel=0.034,
        coat=dict(back="#3a2414", side="#4e321c", belly="#38230f", legs="#2b1a0e", face="#5e4025", muzzle="#86684a"),
    ),
    "lion": dict(
        pelvis=(0.88, -0.62), spine=(0.92, -0.2), chest=(0.88, 0.30), neck=(1.00, 0.55), head=(1.14, 0.78),
        nose=(1.045, 1.035), tail=[(0.90, -0.78), (0.62, -1.02), (0.42, -1.28)],
        front=(0.14, (0.86, 0.38), (0.58, 0.28), (0.26, 0.36), (0.055, 0.38), (0.035, 0.49)),
        hind=(0.14, (0.82, -0.60), (0.56, -0.40), (0.27, -0.70), (0.06, -0.64), (0.035, -0.51)),
        thick=dict(pelvis=0.19, spine=0.19, chest=0.225, neck=0.165, nape=0.15, skull=0.128, muzzle=(0.09, 0.07), tail=(0.04, 0.026, 0.03),
                   front=(0.12, 0.08, 0.06, 0.068), hind=(0.165, 0.095, 0.058, 0.068)),
        narrow=0.76, belly=0.035, ears=("round", 0.095, 0.062), eye=("#a8792a", 0.018), apart=0.36, chin=0.085, claws=0.0, fur=(0.014, 0.005), voxel=0.026,
        coat=dict(back="#8a6237", side="#a87c4b", belly="#cdb48e", legs="#a98253", face="#b18a59", muzzle="#c9a87c"),
    ),
    "boar": dict(
        pelvis=(0.64, -0.42), spine=(0.72, -0.12), chest=(0.68, 0.22), neck=(0.68, 0.42), head=(0.62, 0.58),
        nose=(0.42, 0.90), tail=[(0.66, -0.62), (0.52, -0.69), (0.38, -0.70)],
        front=(0.11, (0.58, 0.27), (0.38, 0.22), (0.2, 0.25), (0.045, 0.27), (0.02, 0.31)),
        hind=(0.11, (0.56, -0.42), (0.38, -0.32), (0.22, -0.47), (0.045, -0.44), (0.02, -0.40)),
        thick=dict(pelvis=0.2, spine=0.225, chest=0.24, neck=0.2, nape=0.16, skull=0.125, muzzle=(0.075, 0.05), tail=(0.018, 0.012, 0.022),
                   front=(0.1, 0.05, 0.03, 0.032), hind=(0.14, 0.06, 0.032, 0.034)),
        narrow=0.72, belly=0.03, hump=0.06, ears=("pointed", 0.17, 0.07), eye=("#2c1809", 0.014), claws=0.0, hooves=True, tusks=0.09, fur=(0.04, 0.02), voxel=0.024,
        coat=dict(back="#1f1812", side="#3d3026", belly="#2c221a", legs="#17120e", face="#4a3c30", muzzle="#6b5a4a"),
    ),
    "goat": dict(
        pelvis=(0.56, -0.30), spine=(0.58, -0.06), chest=(0.55, 0.18), neck=(0.64, 0.30), head=(0.84, 0.42),
        nose=(0.745, 0.60), tail=[(0.62, -0.42), (0.67, -0.48), (0.68, -0.53)],
        front=(0.08, (0.50, 0.22), (0.36, 0.17), (0.19, 0.20), (0.04, 0.21), (0.015, 0.235)),
        hind=(0.085, (0.50, -0.29), (0.35, -0.20), (0.22, -0.34), (0.04, -0.31), (0.015, -0.285)),
        thick=dict(pelvis=0.13, spine=0.155, chest=0.15, neck=0.095, nape=0.07, skull=0.066, muzzle=(0.046, 0.032), tail=(0.03, 0.03, 0.015),
                   front=(0.065, 0.034, 0.021, 0.024), hind=(0.085, 0.04, 0.022, 0.024)),
        narrow=0.8, belly=0.04, ears=("lop", 0.11, 0.04), eye=("#b59a4a", 0.011), claws=0.0, hooves=True, horns=0.2, beard=True, fur=(0.03, 0.012), voxel=0.015,
        coat=dict(back="#8a8580", side="#a29c94", belly="#c2bdb4", legs="#77706a", face="#98918a", muzzle="#b5aea5"),
    ),
}  # fmt: skip

DARK, IVORY, HORN = "#0b0908", "#d8cba8", "#4d4237"


def linear(color):
    channels = np.array([int(color[i : i + 2], 16) for i in (1, 3, 5)]) / 255
    return np.where(channels <= 0.04045, channels / 12.92, ((channels + 0.055) / 1.055) ** 2.4)


def smoothstep(low, high, value):
    t = np.clip((value - low) / (high - low), 0, 1)
    return t * t * (3 - 2 * t)


def capsule(points, a, b, ra, rb, narrow=1.0):
    """How far points are from a limb that gets thinner from a to b."""
    a, b = np.array(a, float), np.array(b, float)
    scale = np.array([1 / narrow, 1, 1])
    middle = (a + b) / 2
    p, a, b = (points - middle) * scale, (a - middle) * scale, (b - middle) * scale
    along = np.clip(((p - a) @ (b - a)) / max((b - a) @ (b - a), 1e-9), 0, 1)
    return np.linalg.norm(p - a - along[..., None] * (b - a), axis=-1) - (ra + (rb - ra) * along)


def join(a, b, soft):
    h = np.clip(0.5 + 0.5 * (b - a) / soft, 0, 1)
    return b + (a - b) * h - soft * h * (1 - h)


class Animal:
    def __init__(self, name, about):
        self.name, self.about = name, about
        self.bones = []  # (name, parent, position)
        self.segments = {}  # name -> (a, b), for tying the mesh to the bones
        middle = lambda key: (0.0, *about[key])  # noqa: E731
        self.head, self.nose = np.array(middle("head")), np.array(middle("nose"))
        jaw = self.head + (self.nose - self.head) * 0.18 + np.array([0, -about["thick"]["skull"] * 0.45, 0])
        chain = [("pelvis", None), ("spine", "pelvis"), ("chest", "spine"), ("neck", "chest"), ("head", "neck")]
        for bone, parent in chain:
            self.bones.append((bone, parent, np.array(middle(bone))))
        self.bones.append(("jaw", "head", jaw))
        for (bone, _), (after, _) in zip(chain, chain[1:]):
            self.segments[bone] = (middle(bone), middle(after))
        self.segments["head"] = (self.head, self.nose)
        self.segments["jaw"] = (jaw, self.nose - np.array([0, about["thick"]["muzzle"][1] * 1.2, about.get("chin", 0.02)]))
        for i, point in enumerate(about["tail"][:2]):
            self.bones.append((f"tail{i + 1}", "pelvis" if i == 0 else "tail1", np.array((0.0, *point))))
            self.segments[f"tail{i + 1}"] = ((0, *point), (0, *about["tail"][i + 1]))
        for side, sign in (("L", 1), ("R", -1)):
            for limb, parent in (("front", "chest"), ("hind", "pelvis")):
                out, *joints = about[limb]
                spots = [np.array((sign * out, *joint)) for joint in joints]
                for i, joint in enumerate(("upper", "lower", "ankle", "paw")):
                    self.bones.append((f"{limb}_{joint}{side}", f"{limb}_{('upper', 'lower', 'ankle')[i - 1]}{side}" if i else parent, spots[i]))
                    self.segments[f"{limb}_{joint}{side}"] = (spots[i], spots[i + 1])
            skull = about["thick"]["skull"]
            kind, length, width = about["ears"]
            away = {"pointed": (0.62, 0.72, -0.35), "round": (0.72, 0.62, -0.25), "lop": (0.75, 0.45, -0.35)}[kind]
            foot = self.head + skull * np.array([sign * away[0], away[1], away[2]]) * (1.35 if name == "boar" else 1)
            tip = foot + length * np.array({"pointed": (sign * 0.32, 0.93, -0.12), "round": (sign * 0.5, 0.85, -0.1), "lop": (sign * 0.93, -0.25, -0.2)}[kind])
            self.bones.append((f"ear{side}", "head", foot))
            self.segments[f"ear{side}"] = (foot, tip)
        self.names = [bone for bone, _, _ in self.bones]

    def eyes(self):
        skull = self.about["thick"]["skull"]
        towards = (self.nose - self.head) / np.linalg.norm(self.nose - self.head)
        up = np.array([0, towards[2], -towards[1]])
        for sign in (1, -1):
            yield self.head + towards * skull * 0.86 + up * skull * 0.3 + np.array([sign * skull * self.about.get("apart", 0.5), 0, 0]), sign

    def distance(self, p):
        """The soft shape around the skeleton. Below zero is inside."""
        about, thick, narrow = self.about, self.about["thick"], self.about["narrow"]
        at = lambda key, down=0.0: (0.0, about[key][0] - down, about[key][1])  # noqa: E731
        big = thick["chest"]
        body = capsule(p, at("pelvis"), at("spine"), thick["pelvis"], thick["spine"], narrow)
        body = join(body, capsule(p, at("spine", about["belly"]), at("chest", about["belly"]), thick["spine"], thick["chest"], narrow), big * 0.35)
        if "hump" in about:
            body = join(body, capsule(p, (0, about["chest"][0] + about["hump"], about["chest"][1] + 0.02), at("neck"), thick["chest"] * 0.8, thick["neck"] * 0.8, narrow), big * 0.3)
        body = join(body, capsule(p, at("chest"), at("neck"), thick["chest"] * 0.85, thick["neck"], narrow), big * 0.35)
        body = join(body, capsule(p, at("neck"), self.head, thick["neck"], thick["nape"], 0.85), big * 0.25)
        for side in (1, -1):
            for limb, soft in (("front", 0.4), ("hind", 0.45)):
                out, *joints = about[limb]
                spots = [(side * out, *joint) for joint in joints]
                radii = thick[limb]
                leg = capsule(p, spots[0], spots[1], radii[0], radii[1] * 1.12, 0.72)
                leg = join(leg, capsule(p, spots[1], spots[2], radii[1], radii[2], 0.9), radii[1] * 0.7)
                leg = join(leg, capsule(p, spots[2], spots[3], radii[2], radii[2] * 0.95), radii[2] * 0.6)
                leg = join(leg, capsule(p, spots[3], spots[4], radii[3] * 0.95, radii[3] * 0.8, 1.2), radii[3] * 0.6)
                if "hooves" not in about:  # toes
                    for toe in (-1.5, -0.5, 0.5, 1.5):
                        tip = np.array(spots[4]) + radii[3] * np.array([toe * 0.52, -0.1, 0.55 - 0.18 * abs(toe)])
                        leg = join(leg, capsule(p, np.array(spots[4]) + [toe * radii[3] * 0.4, 0, 0], tip, radii[3] * 0.42, radii[3] * 0.36), radii[3] * 0.22)
                body = join(body, leg, radii[0] * soft)
        tail, radii = about["tail"], thick["tail"]
        for i in range(2):
            body = join(body, capsule(p, (0, *tail[i]), (0, *tail[i + 1]), radii[i], radii[i + 1]), radii[0] * 0.8)
        return join(body, self.face(p), thick["skull"] * 0.3)

    def face(self, p):
        about, thick = self.about, self.about["thick"]
        skull, (root, tip) = thick["skull"], thick["muzzle"]
        towards = (self.nose - self.head) / np.linalg.norm(self.nose - self.head)
        up = np.array([0, towards[2], -towards[1]])
        face = capsule(p, self.head - towards * skull * 0.15, self.head + towards * skull * 0.35, skull, skull * 0.86, 0.95)
        for sign in (1, -1):  # cheeks and brows
            cheek = self.head + towards * skull * 0.35 - up * skull * 0.35 + np.array([sign * skull * 0.45, 0, 0])
            face = join(face, np.linalg.norm(p - cheek, axis=-1) - skull * 0.55, skull * 0.3)
        muzzle = capsule(p, self.head + towards * skull * 0.5 - up * skull * 0.06, self.nose - towards * tip * 0.9, root, tip, 0.92)
        face = join(face, muzzle, skull * 0.32)
        for eye, sign in self.eyes():
            socket = np.linalg.norm(p - eye - np.array([sign * 0.25 * skull, 0, 0]) - up * skull * 0.02, axis=-1) - skull * 0.24
            face = -join(-face, socket, skull * 0.1)
            brow = eye + up * skull * 0.26 - towards * skull * 0.05
            face = join(face, np.linalg.norm(p - brow, axis=-1) - skull * 0.17, skull * 0.16)
        a, b = self.segments["jaw"]
        jaw = capsule(p, np.array(a), np.array(b) - towards * tip * 0.6, root * 0.62, tip * (0.45 if self.name == "lion" else 0.6), 0.95)
        face = join(face, jaw, tip * 0.22)
        kind, _, width = about["ears"]
        for side in "LR":
            foot, end = self.segments[f"ear{side}"]
            sign = 1 if side == "L" else -1
            thin = np.array([sign * 0.45, 0.1, 0.9])
            thin /= np.linalg.norm(thin)
            local = p - foot
            depth = local @ thin
            flat = p + 1.6 * depth[..., None] * thin  # squeezes the ear along its thin side
            ear = capsule(flat, foot, end - (end - foot) * (0.3 if kind == "round" else 0.1), width * 0.62, width * (0.62 if kind == "round" else 0.3))
            bowl = capsule(flat, foot + thin * width * 0.62 + (end - foot) * 0.25, end - (end - foot) * 0.3 + thin * width * 0.5, width * 0.36, width * 0.1)
            face = join(face, -join(-ear, bowl, 0.004), width * 0.25)
        if "beard" in about:
            chin = np.array(b) - towards * tip * 1.5
            face = join(face, capsule(p, chin, chin - np.array([0, 0.1, 0.02]), 0.018, 0.004), 0.012)
        return face

    def colour(self, p, normal):
        coat = {part: linear(color) for part, color in self.about["coat"].items()}
        body_low = self.about["chest"][0] - self.about["thick"]["chest"]
        up = normal[:, 1]
        mix = lambda a, b, share: a + (b - a) * share[:, None]  # noqa: E731
        color = mix(np.tile(coat["side"], (len(p), 1)), coat["back"], smoothstep(0.25, 0.9, up + 0.5 * np.sin(p[:, 2] * 40) * 0.12))
        color = mix(color, coat["belly"], smoothstep(0.1, 0.8, -up) * smoothstep(body_low * 0.6, body_low, p[:, 1]))
        color = mix(color, coat["legs"], 1 - smoothstep(body_low * 0.55, body_low * 1.05, p[:, 1]))
        towards = (self.nose - self.head) / np.linalg.norm(self.nose - self.head)
        ahead = (p - self.head) @ towards
        skull, reach = self.about["thick"]["skull"], np.linalg.norm(self.nose - self.head)
        near = (np.linalg.norm(p - self.head, axis=1) < reach * 1.2).astype(float)
        color = mix(color, coat["face"], near * smoothstep(-0.2 * skull, 0.7 * skull, ahead) * (0.35 + 0.65 * (1 - smoothstep(0.1, 0.9, up))))
        color = mix(color, coat["muzzle"], near * smoothstep(skull * 0.9, reach * 0.9, ahead) * (1 - 0.6 * smoothstep(0.2, 0.8, up)))
        for eye, _ in self.eyes():
            color = mix(color, linear(DARK), 0.85 * (1 - smoothstep(skull * 0.19, skull * 0.27, np.linalg.norm(p - eye, axis=1))))
        if self.name == "lion":  # the bridge of the nose is darker, and a line runs down from each eye
            color = mix(color, coat["back"], near * 0.5 * (1 - smoothstep(0.012, 0.04, np.abs(p[:, 0]))) * smoothstep(0.3, 0.7, up))
            for eye, sign in self.eyes():
                line = capsule(p, eye, eye + towards * skull * 0.5 - np.array([0, skull * 0.55, 0]), 0, 0)
                color = mix(color, linear(DARK), 0.6 * (1 - smoothstep(0.006, 0.018, line)))
        a, b = (np.array(point) for point in self.segments["jaw"])  # lips
        lip = a + (b - a) * np.clip((p - a) @ (b - a) / ((b - a) @ (b - a)), 0.25, 1.05)[:, None]
        lip[:, 1] += self.about["thick"]["muzzle"][1] * 0.3
        gap = np.abs(p[:, 1] - lip[:, 1])
        color = mix(color, linear(DARK), near * 0.8 * (1 - smoothstep(0.003, 0.012, gap)) * smoothstep(skull * 0.7, skull, ahead))
        for side in "LR":  # inside of the ears
            foot, end = self.segments[f"ear{side}"]
            close = capsule(p, foot, end, 0, 0) < self.about["ears"][2] * 0.7
            color = mix(color, color * 0.45, close * smoothstep(0.2, 0.8, normal[:, 2]))
        if self.name == "wolf":
            color = mix(color, coat["back"], 0.8 * (1 - smoothstep(0.0, 0.12, np.linalg.norm(p - np.array((0, *self.about["tail"][2])), axis=1))))
        if self.name == "lion":
            color = mix(color, linear("#2b1a0d"), 1 - smoothstep(0.04, 0.1, np.linalg.norm(p - np.array((0, *self.about["tail"][2])), axis=1)))
        return color

    def fur(self, p):
        """How long the fur is, as a share of the longest."""
        longest, least = self.about["fur"]
        skull = self.about["thick"]["skull"]
        low = smoothstep(self.about["chest"][0] * 0.25, self.about["chest"][0] * 0.8, p[:, 1])
        length = least + (longest - least) * low
        towards = (self.nose - self.head) / np.linalg.norm(self.nose - self.head)
        ahead = (p - self.head) @ towards
        near = np.linalg.norm(p - self.head, axis=1) < np.linalg.norm(self.nose - self.head) * 1.15
        length = np.where(near, length + (least * 0.3 - length) * smoothstep(-skull * 0.9, skull * 0.7, ahead), length)
        for side in "LR":
            foot, end = self.segments[f"ear{side}"]
            length = np.where(capsule(p, foot + (end - foot) * 0.3, end + (end - foot) * 0.2, 0, 0) < self.about["ears"][2], np.minimum(length, least * 0.4), length)
        tail = capsule(p, (0, *self.about["tail"][1]), (0, *self.about["tail"][2]), 0, 0) < 0.12
        length = np.where(tail & (self.name in ("wolf", "lion", "boar")), longest, length)
        ruff = np.exp(-((np.linalg.norm(p - np.array((0, *self.about["neck"])), axis=1) / (self.about["thick"]["chest"] * 1.3)) ** 2))
        length *= 1 + 0.45 * ruff
        if "hump" in self.about and self.name == "boar":  # bristles along the back
            length *= 1 + 1.2 * np.exp(-((p[:, 0] / 0.035) ** 2)) * smoothstep(0.75, 0.9, p[:, 1] / self.about["spine"][0])
        return length

    def ties(self, p):
        """The bones each point follows, and how much."""
        far = np.stack([capsule(p, *self.segments[bone], 0, 0) for bone in self.names], 1)
        thick = self.about["thick"]
        girth = {"pelvis": thick["pelvis"], "spine": thick["spine"], "chest": thick["chest"], "neck": thick["neck"], "head": thick["skull"], "jaw": thick["muzzle"][1]}
        for i, bone in enumerate(self.names):
            limb = "front" if bone.startswith("front") else "hind" if bone.startswith("hind") else None
            radius = girth.get(bone) or (thick[limb][("upper", "lower", "ankle", "paw").index(bone.split("_")[1][:-1])] if limb else 0.03)
            far[:, i] = np.maximum(far[:, i] / radius, 0.05)
            if bone[-1] in "LR":  # legs do not pull at the other side
                far[:, i] += 6 * smoothstep(0.0, 0.03, p[:, 0] * (-1 if bone[-1] == "L" else 1))
        jaw = self.names.index("jaw")
        a, b = (np.array(point) for point in self.segments["jaw"])
        line = a[1] + (b[1] - a[1]) * np.clip((p[:, 2] - a[2]) / (b[2] - a[2]), 0, 1) + thick["muzzle"][1] * 0.3
        far[:, jaw] = np.where((p[:, 1] < line) & (p[:, 2] > a[2]), 0.02, 50)
        pull = far**-5.0
        best = np.argsort(-pull, 1)[:, :4]
        weights = np.take_along_axis(pull, best, 1)
        return best.astype(np.uint8), (weights / weights.sum(1, keepdims=True)).astype(np.float32)

    def mesh(self):
        """Coarse over the body, fine on the head, where people look."""
        about = self.about
        fine = about["voxel"] * 0.45
        cut = self.head + (np.array((0, *about["neck"])) - self.head) * 0.35
        along = (self.head - np.array((0, *about["neck"])))
        along /= np.linalg.norm(along)
        reach = 0.12 + about["thick"]["chest"]
        low = np.array([-reach - about["front"][0], -0.03, min(z for _, z in about["tail"]) - 0.12])
        high = np.array([-low[0], max(self.head[1], about["spine"][0]) + 0.35, self.nose[2] + 0.12])
        parts = []
        for step, near in ((about["voxel"], False), (fine, True)):
            a, b = (self.head - 0.32 * (1 + about["thick"]["skull"] * 2), self.head + 0.32 * (1 + about["thick"]["skull"] * 2)) if near else (low, high)
            a, b = np.maximum(a, low), np.minimum(b, high)
            axes = [np.arange(a[i], b[i] + step, step) for i in range(3)]
            grid = np.stack(np.meshgrid(*axes, indexing="ij"), -1).reshape(-1, 3)
            field = np.concatenate([self.distance(chunk) for chunk in np.array_split(grid, max(1, len(grid) // 200000))])
            points, faces, _, _ = marching_cubes(field.reshape([len(axis) for axis in axes]), 0, spacing=(step,) * 3)
            points = points + a
            beyond = (points[faces].mean(1) - cut) @ along
            faces = faces[beyond > -step if near else beyond < step * 1.2][:, ::-1]
            used, faces = np.unique(faces, return_inverse=True)
            parts.append((points[used], faces.reshape(-1, 3)))
        points = np.concatenate([parts[0][0], parts[1][0]])
        faces = np.concatenate([parts[0][1], parts[1][1] + len(parts[0][0])])
        points[:, 1] = np.maximum(points[:, 1], 0.004)
        normal = np.stack([self.distance(points + step) - self.distance(points - step) for step in np.eye(3) * 0.004], 1)
        normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-9)
        a, b, c = (points[faces[:, i]] for i in range(3))
        if (np.einsum("ij,ij->i", np.cross(b - a, c - a), normal[faces[:, 0]])).mean() < 0:
            faces = faces[:, ::-1]
        return points, faces, normal

    def hard(self):
        """Eyes, nose, teeth, claws, hooves, horns: smooth things without fur."""
        about, thick = self.about, self.about["thick"]
        parts = []
        towards = (self.nose - self.head) / np.linalg.norm(self.nose - self.head)
        up = np.array([0, towards[2], -towards[1]])
        color, size = about["eye"]
        for eye, sign in self.eyes():
            out = np.array([sign * 0.8, 0.12, 0]) + towards * 0.55  # where the skin really is
            reach = np.linspace(-1, 1.5, 200) * thick["skull"]
            inside = self.distance(eye + reach[:, None] * out / np.linalg.norm(out)) < 0
            eye = eye + (reach[inside].max() - size * 0.35) * out / np.linalg.norm(out)
            parts.append((*ball(eye, size), linear(color), "head"))
            look = np.array([sign * 0.75, 0.05, 0.0]) + towards * 0.7
            look /= np.linalg.norm(look)
            pupil = (0.25, 0.55, 0.55) if self.name in ("wolf", "lion", "bear") else (0.25, 0.4, 0.62)
            parts.append((*ball(eye + look * size * 0.86, size, pupil, look), linear("#030202"), "head"))
        tip = thick["muzzle"][1]
        if "hooves" in about and self.name == "boar":
            parts.append((*ball(self.nose + towards * tip * 0.05, tip * 0.95, (0.35, 1, 1), towards), linear("#5a4438"), "head"))
            for sign in (1, -1):
                parts.append((*ball(self.nose + towards * tip * 0.38 + np.array([sign * tip * 0.38, 0, 0]), tip * 0.2, (0.4, 1.3, 1), towards), linear(DARK), "head"))
        elif self.name != "goat":
            flat = self.name == "lion"
            parts.append((*ball(self.nose - towards * tip * (0.2 if flat else 0.35) + up * tip * (0.62 if flat else 0.35), tip * (0.24 if self.name == "lion" else 0.6), (0.8, 0.75, 1.5 if flat else 1.15), towards), linear("#33201b" if flat else DARK), "head"))
        a, b = (np.array(point) for point in self.segments["jaw"])
        if self.name in ("wolf", "bear", "lion"):
            for sign in (1, -1):
                foot = self.nose - towards * tip * 1.25 + np.array([sign * tip * 0.62, 0, 0]) - up * tip * 0.55
                parts.append((*spike(foot, foot - up * tip * 0.95 - towards * tip * 0.15, tip * 0.17), linear(IVORY), "head"))
                foot = b - towards * tip * 0.95 + np.array([sign * tip * 0.42, tip * 0.35, 0])
                parts.append((*spike(foot, foot + up * tip * 0.7, tip * 0.14), linear(IVORY), "jaw"))
                for i in range(4):
                    foot = self.nose - towards * tip * (1.75 + 0.5 * i) + np.array([sign * tip * (0.66 + 0.05 * i), 0, 0]) - up * tip * 0.6
                    parts.append((*spike(foot, foot - up * tip * 0.36, tip * 0.15), linear(IVORY), "head"))
            tongue = b - towards * tip * 1.6 + np.array([0, tip * 0.42, 0])
            parts.append((*ball(tongue, tip * 1.3, (1.2, 0.18, 0.4), towards), linear("#8a3d3a"), "jaw"))
        if "tusks" in about:
            for sign in (1, -1):
                foot = b - towards * tip * 1.2 + np.array([sign * tip * 0.8, tip * 0.2, 0])
                bend = foot + np.array([sign * 0.028, 0.035, 0.012])
                parts.append((*horn([foot, bend, bend + np.array([-sign * 0.004, about["tusks"] * 0.6, -0.012])], 0.011), linear(IVORY), "jaw"))
        if "horns" in about:
            for sign in (1, -1):
                foot = self.head + thick["skull"] * np.array([sign * 0.38, 0.75, 0.0])
                back = [foot + about["horns"] * np.array([sign * 0.25 * t, 0.85 * np.sin(t * 1.7) * 0.9, -0.95 * t**1.4]) for t in np.linspace(0, 1, 8)]
                parts.append((*horn(back, 0.017), linear(HORN), "head"))
        for side, sign in (("L", 1), ("R", -1)):
            for limb in ("front", "hind"):
                out, *joints = about[limb]
                foot, radius = np.array((sign * out, *joints[4])), thick[limb][3]
                if "hooves" in about:
                    for half in (-1, 1):
                        parts.append((*ball(foot + np.array([half * radius * 0.42, 0.012, 0.004]), radius, (0.42, 0.62, 0.95)), linear("#1a1512"), f"{limb}_paw{side}"))
                elif about["claws"]:
                    for toe in (-1.5, -0.5, 0.5, 1.5):
                        at = foot + radius * np.array([toe * 0.52, 0.0, 0.8 - 0.18 * abs(toe)])
                        parts.append((*spike(at, at + about["claws"] * np.array([0, -0.45, 0.9]), about["claws"] * 0.2), linear("#241c16"), f"{limb}_paw{side}"))
        points, normals, colors, bones, faces, count = [], [], [], [], [], 0
        for p, n, f, color, bone in parts:
            points.append(p), normals.append(n), colors.append(np.tile(color, (len(p), 1)))
            bones.append(np.full(len(p), self.names.index(bone))), faces.append(f + count)
            count += len(p)
        ties = np.zeros((count, 4), np.uint8)
        ties[:, 0] = np.concatenate(bones)
        weights = np.zeros((count, 4), np.float32)
        weights[:, 0] = 1
        return np.concatenate(points), np.concatenate(faces), np.concatenate(normals), np.concatenate(colors), ties, weights


def frame(axis):
    """Two directions across `axis`."""
    helper = np.array([0, 1.0, 0]) if abs(axis[1]) < 0.9 else np.array([1.0, 0, 0])
    side = np.cross(helper, axis)
    side /= np.linalg.norm(side)
    return side, np.cross(axis, side)


def ball(middle, radius, shape=(1, 1, 1), axis=None, rows=10, columns=14):
    """An ellipsoid. With an axis, `shape` is (along it, up, sideways)."""
    v, u = np.meshgrid(np.linspace(0, np.pi, rows + 1), np.linspace(0, 2 * np.pi, columns, endpoint=False), indexing="ij")
    unit = np.stack([np.sin(v) * np.cos(u), np.cos(v), np.sin(v) * np.sin(u)], -1).reshape(-1, 3)
    if axis is None:
        basis, scale = np.eye(3), np.array(shape)
    else:
        side, up = frame(np.array(axis))
        basis, scale = np.stack([axis, up, side]), np.array(shape)
    points, normals = (unit * scale) @ basis * radius + middle, (unit / scale) @ basis
    return points, normals / np.linalg.norm(normals, axis=1, keepdims=True), sheet(rows + 1, columns, points, middle)


def sheet(rows, columns, points, middle=None):
    faces = []
    for i in range(rows - 1):
        for j in range(columns):
            a, b = i * columns + j, i * columns + (j + 1) % columns
            faces += [(a, b, a + columns), (b, b + columns, a + columns)]
    faces = np.array(faces)
    a, b, c = (points[faces[:, i]] for i in range(3))
    outward = (a + b + c) / 3 - (points.mean(0) if middle is None else middle)
    return faces[:, ::-1] if (np.einsum("ij,ij->i", np.cross(b - a, c - a), outward)).sum() < 0 else faces


def horn(path, radius, columns=10):
    path = np.array(path, float)
    rings, normals = [], []
    for i, point in enumerate(path):
        axis = path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]
        side, up = frame(axis / np.linalg.norm(axis))
        turns = np.linspace(0, 2 * np.pi, columns, endpoint=False)
        ring = np.cos(turns)[:, None] * side + np.sin(turns)[:, None] * up
        rings.append(point + ring * radius * max(0.04, 1 - (i / (len(path) - 1)) ** 1.5))
        normals.append(ring)
    points = np.concatenate(rings)
    faces = []
    for i in range(len(path) - 1):
        for j in range(columns):
            a, b = i * columns + j, i * columns + (j + 1) % columns
            faces += [(a, b, a + columns), (b, b + columns, a + columns)]
    faces, normals = np.array(faces), np.concatenate(normals)
    a, b, c = (points[faces[:, i]] for i in range(3))
    if np.einsum("ij,ij->i", np.cross(b - a, c - a), normals[faces[:, 0]]).sum() < 0:
        faces = faces[:, ::-1]
    return points, normals, faces


def spike(foot, tip, radius):
    foot, tip = np.array(foot, float), np.array(tip, float)
    return horn([foot, foot + (tip - foot) * 0.5, tip], radius, 7)


class Glb:
    def __init__(self):
        self.data, self.views, self.accessors = bytearray(), [], []

    def add(self, array, kind, target=None, normalized=False):
        types = {np.dtype("float32"): 5126, np.dtype("uint32"): 5125, np.dtype("uint16"): 5123, np.dtype("uint8"): 5121, np.dtype("int8"): 5120}
        while len(self.data) % 4:
            self.data.append(0)
        view = {"buffer": 0, "byteOffset": len(self.data), "byteLength": array.nbytes}
        if target:
            view["target"] = target
        self.views.append(view)
        self.data += array.tobytes()
        accessor = {"bufferView": len(self.views) - 1, "componentType": types[array.dtype], "count": len(array) if kind != "SCALAR" else array.size, "type": kind}
        if normalized:
            accessor["normalized"] = True
        if kind == "VEC3" and array.dtype == np.float32:
            accessor.update(min=array.min(0).tolist(), max=array.max(0).tolist())
        self.accessors.append(accessor)
        return len(self.accessors) - 1

    def save(self, path, rest):
        while len(self.data) % 4:
            self.data.append(0)
        document = {"asset": {"version": "2.0", "generator": "tools/build_animals.py"}, **rest, "buffers": [{"byteLength": len(self.data)}], "bufferViews": self.views, "accessors": self.accessors}
        text = json.dumps(document, separators=(",", ":")).encode()
        text += b" " * (-len(text) % 4)
        with open(path, "wb") as file:
            file.write(struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(text) + 8 + len(self.data)))
            file.write(struct.pack("<II", len(text), 0x4E4F534A) + text + struct.pack("<II", len(self.data), 0x004E4942) + self.data)


def save(name, bones, meshes):
    """`meshes` are (material, points, faces, normals, colours, bones, weights, fur length or None)."""
    glb = Glb()
    names = [bone for bone, _, _ in bones]
    where = {bone: position for bone, _, position in bones}
    nodes = []
    for bone, parent, position in bones:
        node = {"name": bone, "translation": (position - (where[parent] if parent else 0)).tolist()}
        children = [names.index(other) for other, above, _ in bones if above == bone]
        nodes.append({**node, "children": children} if children else node)
    inverse = np.tile(np.eye(4, dtype=np.float32), (len(bones), 1, 1))
    inverse[:, 3, :3] = -np.array([position for _, _, position in bones])
    skin = {"joints": list(range(len(bones))), "inverseBindMatrices": glb.add(inverse.reshape(-1, 16), "MAT4")}
    made, materials = [], []
    for material, points, faces, normals, colors, ties, weights, fur in meshes:
        attributes = {
            "POSITION": glb.add(points.astype(np.float32), "VEC3", 34962),
            "NORMAL": glb.add(normals.astype(np.float32), "VEC3", 34962),
            "COLOR_0": glb.add(np.concatenate([np.clip(colors, 0, 1) * 65535, np.full((len(points), 1), 65535)], 1).astype(np.uint16), "VEC4", 34962, True),
            "JOINTS_0": glb.add(ties, "VEC4", 34962),
            "WEIGHTS_0": glb.add(weights, "VEC4", 34962),
        }
        if fur is not None:
            attributes["TEXCOORD_0"] = glb.add(np.stack([fur, fur * 0], 1).astype(np.float32), "VEC2", 34962)
        index = faces.reshape(-1).astype(np.uint16 if len(points) < 65536 else np.uint32)
        made.append({"primitives": [{"attributes": attributes, "indices": glb.add(index, "SCALAR", 34963), "material": len(materials)}]})
        materials.append({"name": material, "pbrMetallicRoughness": {"metallicFactor": 0, "roughnessFactor": 0.95 if material == "coat" else 0.25}})
        nodes.append({"name": material, "mesh": len(made) - 1, "skin": 0})
    roots = [names.index(bone) for bone, parent, _ in bones if parent is None] + list(range(len(bones), len(nodes)))
    os.makedirs(OUTPUT, exist_ok=True)
    path = os.path.join(OUTPUT, f"{name}.glb")
    glb.save(path, {"scene": 0, "scenes": [{"nodes": roots}], "nodes": nodes, "skins": [skin], "meshes": made, "materials": materials})
    print(name, sum(len(mesh[2]) for mesh in meshes), "triangles", os.path.getsize(path) // 1024, "kB")


def build(name):
    animal = Animal(name, ANIMALS[name])
    points, faces, normals = animal.mesh()
    ties, weights = animal.ties(points)
    p, f, n, colors, t, w = animal.hard()
    save(name, animal.bones, [
        ("coat", points, faces, normals, animal.colour(points, normals), ties, weights, animal.fur(points)),
        ("hard", p, f, n, colors, t, w, None),
    ])  # fmt: skip


def build_snake():
    """A viper of 90 cm, stretched out along z with its head at 0. It has a zigzag down its back."""
    length, joints, rings, columns = 0.9, 18, 150, 12
    along = np.linspace(0, 1, rings)
    head = np.exp(-(((along - 0.035) / 0.022) ** 2))
    radius = 0.021 * np.clip(along / 0.012, 0.25, 1) ** 0.5 * (1 - smoothstep(0.7, 1.0, along) * 0.93) * (0.72 + 0.28 * smoothstep(0.06, 0.3, along))
    wide, high = radius * (1 + 0.55 * head), radius * (0.85 + 0.1 * head)
    turns = np.linspace(0, 2 * np.pi, columns, endpoint=False)
    a, t = np.meshgrid(np.arange(rings), turns, indexing="ij")
    points = np.stack([np.cos(t) * wide[a], high[a] * (1 + np.sin(t)) + 0.001, -along[a] * length], -1).reshape(-1, 3)
    normals = np.stack([np.cos(t) / wide[a], np.sin(t) / high[a], np.zeros_like(t)], -1).reshape(-1, 3)
    normals /= np.linalg.norm(normals, axis=1, keepdims=True)
    faces = sheet(rings, columns, points)
    if np.einsum("ij,ij->i", np.cross(points[faces[:, 1]] - points[faces[:, 0]], points[faces[:, 2]] - points[faces[:, 0]]), normals[faces[:, 0]]).sum() < 0:
        faces = faces[:, ::-1]
    zigzag = np.abs(np.abs((points[:, 2] * 26) % 2 - 1) * 2 - 1) * 0.6 - 0.3
    ridge = np.sin(t).reshape(-1)
    across = np.cos(t).reshape(-1)
    dark = smoothstep(0.35, 0.6, ridge) * (np.abs(across - zigzag) < 0.42)
    color = linear("#8d8068") + (linear("#241b14") - linear("#8d8068")) * dark[:, None]
    color = color + (linear("#5a5142") - color) * smoothstep(0.1, 0.8, -ridge)[:, None]
    bones = [(f"joint{i}", f"joint{i - 1}" if i else None, np.array([0, 0.018, -i * length / joints])) for i in range(joints)]
    place = np.clip(-points[:, 2] / length * joints - 0.5, 0, joints - 1)
    first = np.floor(place).astype(int)
    ties = np.zeros((len(points), 4), np.uint8)
    ties[:, 0], ties[:, 1] = first, np.minimum(first + 1, joints - 1)
    weights = np.zeros((len(points), 4), np.float32)
    weights[:, 1] = place - first
    weights[:, 0] = 1 - weights[:, 1]
    eyes = [ball((sign * 0.0225, 0.03, -0.022), 0.0042) for sign in (1, -1)]
    p, n = (np.concatenate([eye[i] for eye in eyes]) for i in (0, 1))
    f = np.concatenate([eyes[0][2], eyes[1][2] + len(eyes[0][0])])
    fixed = np.zeros((len(p), 4), np.uint8), np.tile(np.array([1, 0, 0, 0], np.float32), (len(p), 1))
    save("snake", bones, [("scales", points, faces, normals, color, ties, weights, None), ("hard", p, f, n, np.tile(linear("#a8421a"), (len(p), 1)), *fixed, None)])


if __name__ == "__main__":
    for wanted in sys.argv[1:] or [*ANIMALS, "snake"]:
        build_snake() if wanted == "snake" else build(wanted)
