'use client';

import { useRouter } from 'next/navigation';
import { useEffect, useRef, useState } from 'react';
import type { Result } from '../lib/api';
import { Hello } from './Hello';
import { EmptyYear, Problem } from './Problem';

const HOLD = 2400; // long enough to see the tractor hit the snowman
const MAX_RETRIES = 3;
const SHORT_WAIT = 5; // the api asks for this when a recap is nearly ready

const pause = (ms: number) => new Promise((done) => setTimeout(done, ms));

/** Shows the loading screen until the server sends the recap, then whatever came back. */
export function RecapPage({ name, days, reply }: { name: string; days: number; reply: Promise<Result> }) {
  const router = useRouter();
  const [shown, setShown] = useState<{ reply: Promise<Result>; result: Result } | null>(null);
  const started = useRef(0);
  const retries = useRef(0);

  useEffect(() => {
    let left = false;
    const wide = matchMedia('(min-width: 900px) and (min-height: 560px) and (prefers-reduced-motion: no-preference)');
    started.current ||= Date.now();

    async function wait() {
      const result = await reply;
      if (left) return;

      if (!result.ok && result.problem === 'bad-year') return router.replace(`/u/${name}`);

      const soon = !result.ok && result.problem === 'busy' && result.retryAfter !== null && result.retryAfter <= SHORT_WAIT;
      if (soon && retries.current < MAX_RETRIES) {
        await pause(result.retryAfter! * 1000);
        if (left) return;
        retries.current++;
        return router.refresh(); // brings a new reply, while the loading screen stays up
      }

      if (wide.matches) await pause(started.current + HOLD - Date.now());
      if (left) return;
      started.current = 0;
      retries.current = 0;
      if (result.ok) {
        // give /u/name its shareable address, without asking for the recap again
        const address = `/u/${result.recap.user.login}/${result.recap.start.slice(0, 4)}`;
        if (location.pathname !== address) history.replaceState(null, '', address);
      }
      setShown({ reply, result });
    }
    wait();
    return () => {
      left = true;
    };
  }, [reply, name, router]);

  const result = shown?.reply === reply ? shown.result : null;
  return <div aria-live="polite">{screen()}</div>;

  function screen() {
    if (!result) {
      return (
        <Hello key="loading" note title="Hold on..." mood="deadpan" snowman="playing">
          <p>
            Gathering {days} {days === 1 ? 'day' : 'days'} of code for @{name}
            <span className="dots"><i>.</i><i>.</i><i>.</i></span>
          </p>
        </Hello>
      );
    }
    if (!result.ok) {
      if (result.problem === 'bad-year') return null;
      return <Problem key="problem" kind={result.problem} name={name} retry={() => router.refresh()} />;
    }
    if (result.recap.totals.contributions === 0) return <EmptyYear key="empty" recap={result.recap} />;
    return (
      <Hello key="recap" note title={`@${result.recap.user.login}, ${result.recap.start.slice(0, 4)}`} mood="happy">
        <p>{result.recap.totals.contributions} contributions. the rest of the recap comes next.</p>
      </Hello>
    );
  }
}
