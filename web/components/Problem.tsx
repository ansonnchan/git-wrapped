import Link from 'next/link';
import type { Problem as Kind, Recap } from '../lib/api';
import { Hello } from './Hello';
import { NameForm } from './NameForm';
import { YearMenu } from './YearMenu';

export function EmptyYear({ recap }: { recap: Recap }) {
  const { login, years } = recap.user;
  const year = Number(recap.start.slice(0, 4));
  const nearest = recap.nearest_active_year;
  return (
    <Hello note title="Your GitHub was feeling a little shy" mood="deadpan">
      <p>
        no public contributions found for {year}{recap.finished ? '' : ' so far'}.
        <br />
        touching grass or private repos?
      </p>
      <div className="row">
        {nearest && <Link className="go" href={`/u/${login}/${nearest}`} prefetch={false}>Peek at {nearest}</Link>}
        <YearMenu name={login} year={year} years={years} />
      </div>
    </Hello>
  );
}

export function Problem({ kind, name, retry }: { kind: Exclude<Kind, 'bad-year'>; name: string; retry: () => void }) {
  if (kind === 'unknown') {
    return (
      <Hello note title="Who?" mood="puzzled">
        <p>couldn’t find @{name} anywhere.</p>
        <NameForm button="Look again" />
      </Hello>
    );
  }
  const { title, text, button, mood } = {
    limit: {
      title: 'Slow down there...',
      text: 'i’m one guy in a snowstorm. give it a minute.',
      button: 'Okay, retry',
      mood: 'angry' as const,
    },
    busy: {
      title: 'You’re in the queue...',
      text: 'don’t worry, it’s BFS. you’ll get visited eventually.',
      button: 'Am I next?',
      mood: 'deadpan' as const,
    },
    down: {
      title: 'GitHub’s taking a s(n)ow day...',
      text: 'we’ve asked very nicely, but you might need to wait a little bit (sorry).',
      button: 'Knock again',
      mood: 'angry' as const,
    },
  }[kind];
  return (
    <Hello note title={title} mood={mood}>
      <p>{text}</p>
      <div className="row">
        <button className="go" onClick={retry}>{button}</button>
      </div>
    </Hello>
  );
}
