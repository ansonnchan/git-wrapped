'use client';

import { useEffect, useRef, type ReactNode } from 'react';
import { startSnow } from '../lib/snow';

function grain() {
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = 160;
  const c = canvas.getContext('2d')!;
  const image = c.createImageData(160, 160);
  for (let i = 0; i < image.data.length; i += 4) {
    image.data.fill(Math.random() * 255, i, i + 3);
    image.data[i + 3] = 255;
  }
  c.putImageData(image, 0, 0);
  return `url(${canvas.toDataURL()})`;
}

/** The snowy cabin scene. It lives in the layout, so it stays put while the pages on it change. */
export function Clearing({ children }: { children: ReactNode }) {
  const plate = useRef<HTMLDivElement>(null);
  const left = useRef<HTMLImageElement>(null);
  const right = useRef<HTMLImageElement>(null);
  const snow = useRef<HTMLCanvasElement>(null);
  const paper = useRef<HTMLDivElement>(null);

  useEffect(() => {
    paper.current!.style.backgroundImage = grain();
    return startSnow(snow.current!, [
      [plate.current!, 7],
      [left.current!, 26],
      [right.current!, 26],
    ]);
  }, []);

  return (
    <div className="winter">
      <div className="plate" ref={plate}>
        <img src="/scene/back.jpg" alt="" />
        <div className="lamp" />
        <div className="smoke">
          {[0, 1, 2, 3, 4, 5].map((i) => (
            <i key={i} style={{ animationDelay: `${(-i * 11) / 6}s` }} />
          ))}
        </div>
      </div>
      <img className="side left" src="/scene/left.webp" alt="" ref={left} />
      <img className="side right" src="/scene/right.webp" alt="" ref={right} />
      <div className="veil" />
      <main>{children}</main>
      <canvas aria-hidden="true" ref={snow} />
      <div className="grain" ref={paper} />
    </div>
  );
}
