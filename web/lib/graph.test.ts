import assert from 'node:assert/strict';
import { test } from 'node:test';
import { yearGraph } from './graph.ts';

const daysOf = (year: number, counts: number[]) =>
  counts.map((count, i) => ({ date: new Date(Date.UTC(year, 0, 1 + i)).toISOString().slice(0, 10), count }));

test('every day of the year is drawn once, on its own weekday', () => {
  for (const [year, length] of [[2024, 366], [2025, 365], [2023, 365]]) {
    const cells = yearGraph(year, daysOf(year, Array(length).fill(1))).flatMap((half) => half.columns.flat());
    assert.equal(cells.length, length);
    const weekdays = Array.from({ length }, (_, i) => new Date(Date.UTC(year, 0, 1 + i)).getUTCDay());
    assert.deepEqual(cells.map((cell) => cell.row), weekdays);
    assert.ok(cells.every((cell) => !cell.future));
  }
});

test('months are labelled above the week they start in', () => {
  // 2026 starts on a thursday, and february on a sunday
  const [first, second] = yearGraph(2026, []);
  assert.deepEqual(first.months.slice(0, 2), [{ name: 'Jan', column: 0, row: 4 }, { name: 'Feb', column: 5, row: 0 }]);
  assert.equal(second.months[0].name, 'Jul');
});

test('days that have not happened yet are marked', () => {
  const cells = yearGraph(2026, daysOf(2026, [0, 3])).flatMap((half) => half.columns.flat());
  assert.deepEqual(cells.slice(0, 3).map((cell) => cell.future), [false, false, true]);
});

test('shades go from quiet to busy', () => {
  const levels = yearGraph(2026, daysOf(2026, [0, 1, 2, 3, 4, 5, 6, 7, 8]))[0].columns.flat().slice(0, 9).map((cell) => cell.level);
  assert.deepEqual(levels, [0, 1, 1, 1, 2, 2, 3, 3, 4]);
  assert.equal(yearGraph(2026, daysOf(2026, [5]))[0].columns[0][0].level, 1);
});
