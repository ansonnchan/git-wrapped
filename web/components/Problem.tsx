import Link from 'next/link';
import type { Problem as Kind, Recap } from '../lib/api';
import { otherYear, yearName } from '../lib/dates';
import { readName } from '../lib/names';
import { yearOf } from '../lib/words';
import { Account } from './Account';
import { Hello } from './Hello';
import { NameForm } from './NameForm';
import { ReplayIcon } from './ReplayIcon';

export function EmptyYear({ recap, invite }: { recap: Recap; invite: boolean }) {
  const year = yearOf(recap);
  const today = new Date();
  const other = otherYear(year, recap.user.years, today);
  return (
    <Hello note title={recap.includes_private ? 'A remarkably productive year' : 'Your GitHub was feeling a little shy'} mood="deadpan">
      {recap.includes_private ? (
        <p>of doing absolutely nothing{recap.finished ? '' : ' so far'}.</p>
      ) : (
        <p>
          no public contributions found for {year}{recap.finished ? '' : ' so far'}.
          <br />
          touching grass or private repos?
        </p>
      )}
      <div className="row">
        {other && <Link className="go" href={`/u/${recap.user.login}/${other}`} prefetch={false}>See {yearName(other, today)}</Link>}
        <Link className="icon" href="/" aria-label="Try another name" title="Try another name">
          <svg className="line-icon" viewBox="0 0 20 20" aria-hidden="true"><path d="M8.5 3a5.5 5.5 0 1 0 0 11 5.5 5.5 0 0 0 0-11M12.6 12.6L17 17" /></svg>
        </Link>
      </div>
      <Account recap={recap} invite={invite} />
    </Hello>
  );
}

export function Problem({ kind, name, retry }: { kind: Exclude<Kind, 'bad-year'>; name: string; retry: () => void }) {
  if (kind === 'unknown') {
    return (
      <Hello note title="Who?" mood="puzzled">
        <p>couldn’t find {readName(name) ? `@${name}` : 'anyone by that name'} anywhere.</p>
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
        <button className="icon" aria-label={button} title={button} onClick={retry}>
          <ReplayIcon />
        </button>
      </div>
    </Hello>
  );
}
