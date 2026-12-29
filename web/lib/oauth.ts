import { createHash, randomBytes } from 'node:crypto';
import type { Session } from './session';

const SCOPE = 'read:user'; // counts private work, but cannot open or change anything

/** Whether sign-in is set up. Without it, the site works as before. */
export const canSignIn = () =>
  Boolean(process.env.GITHUB_CLIENT_ID && process.env.GITHUB_CLIENT_SECRET && (process.env.SESSION_SECRET ?? '').length >= 32);

export const randomText = () => randomBytes(32).toString('base64url');
const callback = (origin: string) => `${origin}/auth/callback`;

/** Github's page that asks the visitor for permission. */
export function permissionPage(origin: string, state: string, verifier: string) {
  const url = new URL('https://github.com/login/oauth/authorize');
  url.search = new URLSearchParams({
    client_id: process.env.GITHUB_CLIENT_ID!,
    redirect_uri: callback(origin),
    scope: SCOPE,
    state,
    code_challenge: createHash('sha256').update(verifier).digest('base64url'),
    code_challenge_method: 'S256',
  }).toString();
  return url;
}

/** Swaps the one-time code for a token, and asks whose it is. Null if github says no. */
export async function finishSignIn(origin: string, code: string, verifier: string): Promise<Session | null> {
  try {
    const reply = await fetch('https://github.com/login/oauth/access_token', {
      method: 'POST',
      headers: { Accept: 'application/json' },
      body: new URLSearchParams({
        client_id: process.env.GITHUB_CLIENT_ID!,
        client_secret: process.env.GITHUB_CLIENT_SECRET!,
        code,
        redirect_uri: callback(origin),
        code_verifier: verifier,
      }),
      signal: AbortSignal.timeout(10_000),
    });
    const { access_token: token, scope } = (await reply.json()) as { access_token?: string; scope?: string };
    // without the scope, private work would be missing while we say it is included
    if (!token || !scope?.split(/[ ,]/).includes(SCOPE)) return null;

    const user = await fetch('https://api.github.com/user', {
      headers: { Authorization: `Bearer ${token}` },
      signal: AbortSignal.timeout(10_000),
    });
    if (!user.ok) return null;
    return { token, login: ((await user.json()) as { login: string }).login };
  } catch (error) {
    console.error(`sign in failed: ${error instanceof Error ? error.name : 'unknown error'}`);
    return null;
  }
}

/** Cancels the token at github. Signing out here works even if this fails. */
export async function cancelToken(token: string) {
  const { GITHUB_CLIENT_ID: id, GITHUB_CLIENT_SECRET: secret } = process.env;
  try {
    await fetch(`https://api.github.com/applications/${id}/token`, {
      method: 'DELETE',
      headers: { Authorization: `Basic ${Buffer.from(`${id}:${secret}`).toString('base64')}` },
      body: JSON.stringify({ access_token: token }),
      signal: AbortSignal.timeout(5_000),
    });
  } catch (error) {
    console.error(`cancelling a token failed: ${error instanceof Error ? error.name : 'unknown error'}`);
  }
}
