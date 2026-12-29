import { useEffect, useRef, useState } from 'react';
import type { Live, World } from '@/world/World';

interface Props {
  live: Live;
  selected: string | null;
  /** The village to look at */
  village: number;
  onSelect: (name: string | null) => void;
}

type Stage = 'building' | 'ready' | 'failed';

/** The 3D world, filling its container. */
export const WorldCanvas = ({ live, selected, village, onSelect }: Props) => {
  const container = useRef<HTMLDivElement>(null);
  const [world, setWorld] = useState<World | null>(null);
  const [stage, setStage] = useState<Stage>('building');
  const select = useRef(onSelect);
  select.current = onSelect;

  useEffect(() => {
    let built: World | null = null;
    let left = false;
    const build = async () => {
      // Loaded on demand, because the landscape code and its textures are large.
      const { World } = await import('@/world/World');
      if (left) return;
      built = new World(container.current!, (name) => select.current(name));
      await built.load();
      if (!left) setWorld(built);
    };
    build().catch((error) => {
      console.error(error);
      if (!left) setStage('failed');
    });
    return () => {
      left = true;
      built?.dispose();
    };
  }, []);

  useEffect(() => {
    if (!world) return;
    let left = false;
    world
      .show(live)
      .then(() => {
        if (left) return;
        world.start();
        setStage('ready');
      })
      .catch((error) => {
        console.error(error);
        if (!left) setStage('failed');
      });
    return () => {
      left = true;
    };
  }, [world, live]);

  useEffect(() => world?.select(selected, village), [world, selected, village]);

  return (
    <div ref={container} className="world-canvas">
      {stage !== 'ready' && (
        <div className="world-notice">
          {stage === 'building' ? (
            <p>Growing the forest…</p>
          ) : (
            <p>
              The 3D world could not be drawn. It needs a browser with WebGL 2 and graphics acceleration turned on. The
              village keeps going, and you can still follow it in the panels.
            </p>
          )}
        </div>
      )}
    </div>
  );
};
