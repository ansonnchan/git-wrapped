import { cookies } from 'next/headers';
import { canSignIn } from './oauth';
import { SESSION, unseal, type Session } from './session';

/** Who is signed in, and whether to offer sign-in on this person's recap. */
export async function getViewer(name: string) {
  const session = unseal<Session>((await cookies()).get(SESSION)?.value);
  // signed in as someone else, so this is not them
  const other = session && session.login.toLowerCase() !== name.toLowerCase();
  return { session, invite: canSignIn() && !other };
}
