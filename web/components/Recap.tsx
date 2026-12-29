import { useState } from 'react';
import type { Recap as Data } from '../lib/api';
import { Story } from './Story';
import { Summary } from './Summary';

/** The story, then the summary. Each replay shows the next comparison. */
export function Recap({ recap, invite }: { recap: Data; invite: boolean }) {
  const [replay, setReplay] = useState(0);
  const [done, setDone] = useState(false);

  if (!done) return <Story recap={recap} replay={replay} onEnd={() => setDone(true)} />;
  return (
    <Summary
      recap={recap}
      invite={invite}
      onReplay={() => {
        setReplay(replay + 1);
        setDone(false);
      }}
    />
  );
}
