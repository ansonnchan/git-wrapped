import { NextResponse, type NextRequest } from 'next/server';
import { canSignIn, finishSignIn } from '../../../lib/oauth';
import { SESSION, SESSION_SECONDS, cookieOptions, seal, unseal } from '../../../lib/session';

/** Github sends the visitor back here. */
export async function GET(request: NextRequest) {
  const { origin, searchParams } = request.nextUrl;
  const started = unseal<{ state: string; verifier: string }>(request.cookies.get('signing-in')?.value);
  const code = searchParams.get('code');

  // a different state means this visitor did not start this sign-in
  const ours = canSignIn() && started && started.state === searchParams.get('state');
  const session = ours && code ? await finishSignIn(origin, code, started.verifier) : null;

  const cancelled = searchParams.get('error') === 'access_denied';
  const response = NextResponse.redirect(
    session ? `${origin}/u/${session.login}` : `${origin}/${cancelled ? '' : '?sign-in=failed'}`,
  );
  response.cookies.delete('signing-in');
  if (session) response.cookies.set(SESSION, seal(session, SESSION_SECONDS), cookieOptions(SESSION_SECONDS));
  return response;
}
