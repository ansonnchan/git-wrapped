import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readSession, seal, unseal, type Session } from './session.ts';

process.env.SESSION_SECRET = 'a'.repeat(64);
const session: Session = { token: 'gho_secret', login: 'octocat' };

test('only we can read the cookie', () => {
  const cookie = seal(session, 60);
  assert.deepEqual(unseal(cookie), session);
  assert.ok(!Buffer.from(cookie, 'base64url').toString('latin1').includes('gho_secret'));
  assert.notEqual(cookie, seal(session, 60));
});

test('changed, expired and made-up cookies do not work', () => {
  const cookie = seal(session, 60);
  for (let i = 0; i < cookie.length; i += 9) {
    const changed = cookie.slice(0, i) + (cookie[i] === 'A' ? 'B' : 'A') + cookie.slice(i + 1);
    assert.equal(unseal(changed), null, `letter ${i}`);
  }
  assert.equal(unseal(seal(session, -1)), null);
  for (const bad of [undefined, '', 'nonsense', cookie.slice(0, 30)]) assert.equal(unseal(bad), null);
});

test('the cookie from starting a sign-in does not count as signed in', () => {
  assert.deepEqual(readSession(seal(session, 60)), session);
  assert.equal(readSession(seal({ state: 'a', verifier: 'b' }, 60)), null);
});

test('a cookie from another secret, or no secret, does not work', () => {
  const cookie = seal(session, 60);
  process.env.SESSION_SECRET = 'b'.repeat(64);
  assert.equal(unseal(cookie), null);
  process.env.SESSION_SECRET = '';
  assert.equal(unseal(cookie), null);
  assert.throws(() => seal(session, 60));
  process.env.SESSION_SECRET = 'a'.repeat(64);
});
