import assert from 'node:assert/strict';
import { test } from 'node:test';
import { daysInYear, isYear, openingYear, otherYear, yearName } from './dates.ts';

const at = (text: string) => new Date(`${text}Z`);

test('a new year opens in december', () => {
  assert.equal(openingYear(at('2027-11-30T23:59')), 2026);
  assert.equal(openingYear(at('2027-12-01T00:00')), 2027);
});

test('counts the days in a finished, leap and unfinished year', () => {
  assert.equal(daysInYear(2025, at('2026-12-27T09:00')), 365);
  assert.equal(daysInYear(2024, at('2026-12-27T09:00')), 366);
  assert.equal(daysInYear(2026, at('2026-12-27T09:00')), 361);
  assert.equal(daysInYear(2026, at('2026-01-01T00:01')), 1);
});

test('offers one other year, and never one before 2025', () => {
  const years = [2027, 2026, 2025, 2024];
  assert.equal(otherYear(2026, years, at('2026-12-27T09:00')), 2025);
  assert.equal(otherYear(2025, years, at('2026-12-27T09:00')), 2026);
  assert.equal(otherYear(2026, years, at('2027-06-01T09:00')), 2027);
  assert.equal(otherYear(2027, years, at('2027-06-01T09:00')), 2026);
  assert.equal(otherYear(2025, years, at('2027-06-01T09:00')), 2026);
  assert.equal(otherYear(2026, [2026, 2025], at('2027-06-01T09:00')), 2025); // nothing in 2027 yet
  assert.equal(otherYear(2027, years, at('2027-12-01T09:00')), 2026);
  assert.equal(otherYear(2025, years, at('2025-12-01T09:00')), null);
  assert.equal(otherYear(2026, [2026], at('2026-12-27T09:00')), null);
});

test('only accepts years the site shows', () => {
  const today = at('2026-12-27T09:00');
  assert.ok(isYear('2026', today) && isYear('2025', today));
  assert.ok(isYear('2027', at('2027-01-01T00:00')));
  for (const text of ['2027', '2024', '26', '20x5', '2026.0', '']) assert.equal(isYear(text, today), false, text);
});

test('a year that is not over says so', () => {
  assert.equal(yearName(2027, at('2027-06-01T09:00')), '2027 so far');
  assert.equal(yearName(2026, at('2027-06-01T09:00')), '2026');
});
