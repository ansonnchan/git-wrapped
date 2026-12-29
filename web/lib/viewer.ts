import { cookies } from 'next/headers';
import { canSignIn } from './oauth';
import { SESSION, readSession } from './session';

/** Who is signed in, and whether to offer sign-in on this person's recap. */
export async function getViewer(name: string) {
  const session = readSession((await cookies()).get(SESSION)?.value);
  // signed in as someone else, so this is not them
  const other = session && session.login.toLowerCase() !== name.toLowerCase();
  return { session, invite: canSignIn() && !other };
}
