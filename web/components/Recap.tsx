import { useState } from 'react';
import type { Recap as Data } from '../lib/api';
import { Hello } from './Hello';
import { Story } from './Story';

/** The story, then the summary. Each replay shows the next comparison. */
export function Recap({ recap }: { recap: Data }) {
  const [replay, setReplay] = useState(0);
  const [done, setDone] = useState(false);

  if (!done) return <Story recap={recap} replay={replay} onEnd={() => setDone(true)} />;
  return (
    <Hello note title={`@${recap.user.login}`} mood="happy">
      <p>the summary comes next.</p>
      <div className="row">
        <button className="go" onClick={() => { setReplay(replay + 1); setDone(false); }}>Replay</button>
      </div>
    </Hello>
  );
}
