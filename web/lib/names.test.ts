import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readName } from './names.ts';

test('finds the username in what people type or paste', () => {
  for (const typed of ['octocat', ' octocat ', '@octocat', 'https://github.com/octocat', 'github.com/octocat/']) {
    assert.equal(readName(typed), 'octocat', typed);
  }
});

test('never guesses a different name', () => {
  for (const typed of ['', '  ', '@', 'octo cat', 'octocat!', 'me@example.com', '../admin', 'github.com/octocat/repo', 'a'.repeat(40)]) {
    assert.equal(readName(typed), null, typed);
  }
});
