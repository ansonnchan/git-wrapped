import { NextResponse, type NextRequest } from 'next/server';
import { canSignIn, permissionPage, randomText } from '../../../lib/oauth';
import { cookieOptions, seal } from '../../../lib/session';

const TEN_MINUTES = 10 * 60; // github's code lasts as long

/** Sends the visitor to github, and remembers that we did. */
export function GET(request: NextRequest) {
  const { origin } = request.nextUrl;
  if (!canSignIn()) return NextResponse.redirect(`${origin}/?sign-in=failed`);

  const state = randomText();
  const verifier = randomText();
  const response = NextResponse.redirect(permissionPage(origin, state, verifier));
  response.cookies.set('signing-in', seal({ state, verifier }, TEN_MINUTES), cookieOptions(TEN_MINUTES));
  return response;
}
