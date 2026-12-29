import { createCipheriv, createDecipheriv, createHash, randomBytes } from 'node:crypto';

export const SESSION = 'session';
export const SESSION_SECONDS = 8 * 60 * 60;

export type Session = { token: string; login: string };

function key() {
  // without a secret, anyone could make a cookie
  if (!process.env.SESSION_SECRET) throw new Error('SESSION_SECRET is missing');
  return createHash('sha256').update(process.env.SESSION_SECRET).digest();
}

/** Encrypted, so nobody can read or change what is in the cookie. */
export function seal(value: object, seconds: number) {
  const iv = randomBytes(12);
  const cipher = createCipheriv('aes-256-gcm', key(), iv);
  const text = JSON.stringify({ ...value, expires: Date.now() + seconds * 1000 });
  const sealed = Buffer.concat([cipher.update(text, 'utf8'), cipher.final()]);
  return Buffer.concat([iv, cipher.getAuthTag(), sealed]).toString('base64url');
}

/** What was sealed, or null if it was changed, is too old or was never ours. */
export function unseal<T>(cookie: string | undefined): T | null {
  if (!cookie) return null;
  try {
    const data = Buffer.from(cookie, 'base64url');
    const decipher = createDecipheriv('aes-256-gcm', key(), data.subarray(0, 12), { authTagLength: 16 });
    decipher.setAuthTag(data.subarray(12, 28));
    const text = Buffer.concat([decipher.update(data.subarray(28)), decipher.final()]).toString('utf8');
    const { expires, ...value } = JSON.parse(text);
    return expires > Date.now() ? (value as T) : null;
  } catch {
    return null;
  }
}

/** Who is signed in. The other cookie is sealed the same way, so check it is the right one. */
export function readSession(cookie: string | undefined): Session | null {
  const session = unseal<Partial<Session>>(cookie);
  return session?.token && session.login ? { token: session.token, login: session.login } : null;
}

export const cookieOptions = (seconds: number) => ({
  httpOnly: true, // page code cannot read it
  sameSite: 'lax' as const, // other sites cannot send it with their forms
  secure: process.env.NODE_ENV === 'production',
  path: '/',
  maxAge: seconds,
});
