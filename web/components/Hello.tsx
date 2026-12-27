import type { ReactNode } from 'react';
import { Mascot, type Mood } from './Mascot';

type Props = {
  title: ReactNode;
  mood: Mood;
  snowman?: 'still' | 'playing';
  note?: boolean; // a smaller title, for every page but home
  children: ReactNode;
};

/** A few words over the mascot. */
export function Hello({ title, mood, snowman, note, children }: Props) {
  return (
    <div className={note ? 'hello note' : 'hello'}>
      <h1>{title}</h1>
      {children}
      <Mascot mood={mood} snowman={snowman} />
      <small>An independent project, not affiliated with GitHub or Git</small>
    </div>
  );
}
