'use client';

import { useEffect, useEffectEvent, useState, type CSSProperties, type MouseEvent } from 'react';
import type { Recap } from '../lib/api';
import { HomeLink } from './HomeLink';
import { slidesFor } from './slides';

// a clicked button would otherwise stay selected, and the next key press would outline or press it
const keepFocus = (event: MouseEvent) => event.preventDefault();

const picture = (pose: string) => `/mascot/mascot-${pose}.webp`;

/** The recap as a phone-shaped card over the clearing, one slide after another. */
export function Story({ recap, replay, onEnd }: { recap: Recap; replay: number; onEnd: () => void }) {
  const slides = slidesFor(recap, replay);
  const [at, setAt] = useState(0);
  const [paused, setPaused] = useState(false);
  const { seconds, pose, place, body } = slides[at];

  function move(by: number) {
    if (at + by >= slides.length) onEnd();
    else setAt(Math.max(0, at + by));
  }

  const onKey = useEffectEvent((event: KeyboardEvent) => {
    if (event.ctrlKey || event.metaKey || event.altKey || document.querySelector(':popover-open')) return;
    if (event.key === 'ArrowRight') move(1);
    else if (event.key === 'ArrowLeft') move(-1);
  });
  useEffect(() => {
    const listen = (event: KeyboardEvent) => onKey(event);
    addEventListener('keydown', listen);
    return () => removeEventListener('keydown', listen);
  }, []);

  // load every pose early, so he is there as soon as his card opens
  useEffect(() => {
    for (const { pose } of slidesFor(recap, 0)) new Image().src = picture(pose);
  }, [recap]);

  return (
    <section
      className={paused ? 'story paused' : 'story'}
      style={{ '--d': `${seconds}s` } as CSSProperties}
      aria-label={`Slide ${at + 1} of ${slides.length}`}
    >
      <div className="zones" onMouseDown={keepFocus}>
        <button className="prev" aria-label="Previous" onClick={() => move(-1)}>
          <svg viewBox="0 0 24 24"><path d="M15 4l-8 8 8 8" /></svg>
        </button>
        <button className="next" aria-label="Next" onClick={() => move(1)}>
          <svg viewBox="0 0 24 24"><path d="M9 4l8 8-8 8" /></svg>
        </button>
      </div>
      <div className="deck" key={at}>
        <div className={`pal by-${place}`}><img src={picture(pose)} alt="" /></div>
        <div className="card">
          <div className="bars" aria-hidden="true">
            {slides.map(({ name }, i) => (
              <i key={name} className={i < at ? 'done' : i === at ? 'now' : ''} onAnimationEnd={() => move(1)} />
            ))}
          </div>
          <div className="slide">{body}</div>
        </div>
      </div>
      <div className="controls" onMouseDown={keepFocus}>
        <HomeLink />
        <button className="icon pause" aria-label={paused ? 'Play' : 'Pause'} title={paused ? 'Play' : 'Pause'} onClick={() => setPaused(!paused)}>
          <svg viewBox="0 0 20 20" aria-hidden="true"><path d={paused ? 'M4 2l13 8-13 8z' : 'M4 2h4v16H4zM12 2h4v16h-4z'} /></svg>
        </button>
        <button className="icon" aria-label="Skip to summary" title="Skip to summary" onClick={onEnd}>
          <svg viewBox="0 0 20 20" aria-hidden="true"><path d="M2 3l7 7-7 7zM9 3l7 7-7 7zM16 3h2v14h-2z" /></svg>
        </button>
      </div>
    </section>
  );
}
