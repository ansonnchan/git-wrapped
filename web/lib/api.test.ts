import assert from 'node:assert/strict';
import { beforeEach, mock, test } from 'node:test';
import { getRecap, visitorAddress } from './api.ts';

let reply: () => Response;
const fakeFetch = mock.method(globalThis, 'fetch', async (_url: string | URL | Request, _init?: RequestInit) => reply());
mock.method(console, 'error', () => {});

beforeEach(() => {
  fakeFetch.mock.resetCalls();
  process.env.API_URL = 'https://api.test/';
  process.env.API_SECRET = 'test-secret';
});

test('sends the secret and visitor address to the api', async () => {
  reply = () => Response.json({ finished: true });
  const result = await getRecap('octocat', '2025', '203.0.113.7');

  assert.deepEqual(result, { ok: true, recap: { finished: true } });
  const [url, init] = fakeFetch.mock.calls[0].arguments;
  assert.equal(String(url), 'https://api.test/users/octocat/recap?year=2025');
  const headers = new Headers(init?.headers);
  assert.equal(headers.get('x-api-secret'), 'test-secret');
  assert.equal(headers.get('x-visitor-ip'), '203.0.113.7');
});

test('leaves the year to the api when there is none', async () => {
  reply = () => Response.json({});
  await getRecap('octocat', null, '');
  assert.equal(String(fakeFetch.mock.calls[0].arguments[0]), 'https://api.test/users/octocat/recap');
});

test('turns each api error into a problem', async () => {
  const expected = { 400: 'bad-year', 403: 'busy', 404: 'unknown', 422: 'unknown', 429: 'limit', 500: 'busy', 502: 'down', 503: 'busy' };
  for (const [status, problem] of Object.entries(expected)) {
    reply = () => Response.json({ detail: 'no' }, { status: Number(status) });
    assert.deepEqual(await getRecap('octocat', '2025', ''), { ok: false, problem, retryAfter: null }, status);
  }
});

test('passes on how long to wait', async () => {
  reply = () => Response.json({}, { status: 503, headers: { 'Retry-After': '5' } });
  assert.deepEqual(await getRecap('octocat', '2025', ''), { ok: false, problem: 'busy', retryAfter: 5 });
});

test('survives an unreachable api and a broken reply', async () => {
  const busy = { ok: false, problem: 'busy', retryAfter: null };
  reply = () => {
    throw new TypeError('fetch failed');
  };
  assert.deepEqual(await getRecap('octocat', '2025', ''), busy);
  reply = () => new Response('not json');
  assert.deepEqual(await getRecap('octocat', '2025', ''), busy);
});

test('never calls the api with a bad name or year', async () => {
  for (const name of ['', '../admin', 'a b', 'a'.repeat(40)]) {
    assert.deepEqual(await getRecap(name, '2025', ''), { ok: false, problem: 'unknown', retryAfter: null });
  }
  assert.deepEqual(await getRecap('octocat', '20x5', ''), { ok: false, problem: 'bad-year', retryAfter: null });
  assert.equal(fakeFetch.mock.callCount(), 0);
});

test('reads the visitor address from the first entry', () => {
  assert.equal(visitorAddress(new Headers({ 'x-forwarded-for': '203.0.113.7, 10.0.0.1' })), '203.0.113.7');
  assert.equal(visitorAddress(new Headers()), '');
});

const session = { token: 'visitor-token', login: 'Octocat' };
const sentTokens = () => fakeFetch.mock.calls.map(({ arguments: [, init] }) => new Headers(init?.headers).get('x-github-token'));

test('sends the token for the visitor’s own recap only', async () => {
  reply = () => Response.json({});
  await getRecap('octocat', '2025', '', session);
  await getRecap('torvalds', '2025', '', session);
  await getRecap('octocat', '2025', '');
  assert.deepEqual(sentTokens(), ['visitor-token', null, null]);
});

test('shows the public recap when the token stopped working', async () => {
  const replies = [new Response(null, { status: 401 }), Response.json({ finished: true })];
  reply = () => replies.shift()!;
  assert.deepEqual(await getRecap('octocat', '2025', '', session), { ok: true, recap: { finished: true } });
  assert.deepEqual(sentTokens(), ['visitor-token', null]);
});
