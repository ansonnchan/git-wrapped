import assert from 'node:assert/strict';
import { test } from 'node:test';
import { daysInYear, isYear, openingYear } from './dates.ts';

const at = (text: string) => new Date(`${text}Z`);

test('january opens on last year', () => {
  assert.equal(openingYear(at('2027-01-31T23:59')), 2026);
  assert.equal(openingYear(at('2027-02-01T00:00')), 2027);
});

test('counts the days in a finished, leap and unfinished year', () => {
  assert.equal(daysInYear(2025, at('2026-12-27T09:00')), 365);
  assert.equal(daysInYear(2024, at('2026-12-27T09:00')), 366);
  assert.equal(daysInYear(2026, at('2026-12-27T09:00')), 361);
  assert.equal(daysInYear(2026, at('2026-01-01T00:01')), 1);
});

test('only accepts years the api knows', () => {
  const today = at('2026-12-27T09:00');
  assert.ok(isYear('2026', today) && isYear('1970', today));
  for (const text of ['2027', '1969', '26', '20x5', '2026.0', '']) assert.equal(isYear(text, today), false, text);
});
