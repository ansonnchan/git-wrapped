'use client';

import { useEffect, useRef } from 'react';
import { number } from '../lib/words';

const LENGTH = 800;

export function CountUp({ to }: { to: number }) {
  const shown = useRef<HTMLSpanElement>(null);

  useEffect(() => {
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    const start = performance.now();
    let frame = requestAnimationFrame(function step(now) {
      const k = Math.min(1, Math.max(0, (now - start) / LENGTH));
      shown.current!.textContent = number(Math.round(to * (1 - (1 - k) ** 3)));
      if (k < 1) frame = requestAnimationFrame(step);
    });
    return () => cancelAnimationFrame(frame);
  }, [to]);

  // screen readers only get the final number
  return (
    <>
      <span ref={shown} aria-hidden="true">{number(to)}</span>
      <span className="unseen">{number(to)}</span>
    </>
  );
}
