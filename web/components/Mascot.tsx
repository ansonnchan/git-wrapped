'use client';

import { useLayoutEffect, useRef } from 'react';
import { startSnowman } from '../lib/snowman';
import { useMedia } from '../lib/useMedia';

export type Mood = 'large' | 'happy' | 'deadpan' | 'angry' | 'puzzled';

const art = (name: string) => <img src={`/scene/${name}.webp`} alt="" />;

/** The mascot standing in the clearing, with his snowman when the screen is wide enough. */
export function Mascot({ mood, snowman }: { mood: Mood; snowman?: 'still' | 'playing' }) {
  const him = useRef<HTMLDivElement>(null);
  const show = useRef<HTMLDivElement>(null);
  const roomy = useMedia('(min-width: 900px) and (min-height: 560px)');
  const calm = useMedia('(prefers-reduced-motion: reduce)');
  const shown = roomy && snowman !== undefined;
  const playing = snowman === 'playing' && !calm;

  useLayoutEffect(() => {
    if (shown) return startSnowman(him.current!, show.current!, playing);
  }, [shown, playing]);

  return (
    <>
      {shown && (
        <div className="show" aria-hidden="true" ref={show}>
          {[0, 1, 2].map((i) => <div key={i} className="under" />)}
          {[0, 1].map((i) => <div key={i} className="arm">{art('arm')}</div>)}
          <div className="pile">{art('pile')}</div>
          {[0, 1, 2].map((i) => <div key={i} className="ball">{art('ball')}</div>)}
          <div className="face">{art('face')}</div>
          <div className="tractor">
            {art('tractor')}
            <img className="wheel" src="/scene/wheel.webp" alt="" />
            <img className="wheel" src="/scene/wheel.webp" alt="" />
          </div>
          <div className="hat">{art('hat')}</div>
          {Array.from({ length: 26 }, (_, i) => <div key={i} className="puff" />)}
        </div>
      )}
      <div className="him" ref={him}>
        <i />
        <img src={`/mascot/mascot-${mood}.webp`} alt="" />
      </div>
    </>
  );
}
