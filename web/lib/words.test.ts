import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { Personality, Recap, Totals } from './api.ts';
import { ago, bestRanking, changeBadge, changeFrom, changeLine, clock, createdLine, lastYearJoke, lastYearLine, madeOfLine, personalityWords, repoName, streakLine, topPercent, weekdayLine } from './words.ts';

const none: Totals = {
  contributions: 0, commits: 0, pull_requests: 0, issues: 0, reviews: 0, private: 0, repos_with_commits: 0, repos_created: 0,
};
type Changes = Partial<Omit<Recap, 'totals' | 'previous_totals'>> & { totals?: Partial<Totals>; previous_totals?: Partial<Totals> };
const recap = ({ totals, previous_totals, ...rest }: Changes): Recap => ({
  user: { login: 'octocat', avatar: '', years: [2026] },
  includes_private: false, private_failed: false, start: '2026-01-01', end: '2026-12-27', finished: false,
  empty_repos_created: 0, longest_streak: 0, busiest_days: null, active_days: 0, top_weekday: null, top_month: null,
  month_averages: {}, top_repo: null, languages: [], comparisons: [], days: [], personality: null, rankings: {}, updated_at: '',
  ...rest,
  totals: { ...none, ...totals },
  previous_totals: { ...none, ...previous_totals },
});

test('repos under another name keep their owner', () => {
  assert.equal(repoName('octocat/hello', 'Octocat'), 'hello');
  assert.equal(repoName('github/hello', 'octocat'), 'github/hello');
});

test('percentage change, with nothing to divide by and huge jumps', () => {
  assert.equal(changeBadge(50, 0), null);
  assert.equal(changeBadge(40, 40), null);
  assert.equal(changeBadge(1000, 999), null); // rounds to 0%
  assert.equal(changeBadge(138, 100), 'Up 38%');
  assert.equal(changeBadge(1, 100), 'Down 99%');
  assert.equal(changeBadge(2019, 44), 'Up 4.5k%');
});

test('change of the smaller numbers', () => {
  assert.equal(changeFrom(12, 0, 2025), 'up from 0');
  assert.equal(changeFrom(3, 1200, 2025), 'down from 1,200');
  assert.equal(changeFrom(5, 5, 2025), 'same as 2025');
  assert.equal(changeFrom(0, 0, 2025), '');
});

test('last year only counts the same days while a year is unfinished', () => {
  const totals = { contributions: 90 };
  assert.equal(lastYearLine(recap({ totals, previous_totals: { contributions: 44 } })), 'It was 44 by this day last year.');
  assert.equal(lastYearLine(recap({ totals, previous_totals: { contributions: 44 }, finished: true })), 'It was 44 the year before.');
  assert.equal(lastYearLine(recap({ totals })), 'No public contributions by this day last year.');
});

test('jokes only show when they are true', () => {
  assert.equal(lastYearJoke(recap({ totals: { contributions: 30 }, previous_totals: { contributions: 10 } })), 'Slight escalation.');
  assert.equal(lastYearJoke(recap({ totals: { contributions: 29 }, previous_totals: { contributions: 10 } })), null);
  assert.equal(lastYearJoke(recap({ totals: { contributions: 30 } })), null);
  assert.equal(streakLine(recap({ longest_streak: 7 })), '7 of them were in a row. Weekends included.');
  assert.equal(streakLine(recap({ longest_streak: 6 })), '6 of them were in a row.');
  assert.equal(streakLine(recap({ longest_streak: 1 })), 'Never two in a row.');
  assert.equal(weekdayLine({ name: 'Sunday', average: 2 }), 'Weekends are for resting, allegedly.');
  assert.equal(weekdayLine({ name: 'Monday', average: 2.5 }), '2.5 contributions a day, on average');
});

test('the last line accounts for what the four tiles leave out', () => {
  const line = (totals: Partial<Totals>) => madeOfLine(recap({ totals }));
  const real = { contributions: 2022, commits: 902, pull_requests: 106, issues: 11, reviews: 9, private: 978, repos_created: 15 };
  assert.equal(line(real), 'The other 994 were mostly private. We didn’t ask.');
  assert.equal(line({ contributions: 10, commits: 9, private: 1 }), 'The other one was private. We didn’t ask.');
  assert.equal(line({ contributions: 10, commits: 7, repos_created: 3 }), 'The other 3 were new repositories.');
  assert.equal(line({ contributions: 10, commits: 6, private: 2, repos_created: 2 }), 'The other 4 were a bit of everything else.');
  assert.equal(line({ contributions: 9, commits: 9 }), 'Mostly commits.');
  assert.equal(line({ contributions: 9, commits: 4, pull_requests: 5 }), null);
});

test('the private joke is not told twice', () => {
  const totals = { contributions: 10, commits: 4, private: 6 };
  assert.equal(madeOfLine(recap({ totals, personality: { name: 'enigma', value: 60 } })), 'The other 6 were private.');
});

test('personality lines use the number that earned them', () => {
  const line = (name: Personality, value: number, rest: Changes = {}) =>
    personalityWords(recap({ personality: { name, value }, ...rest }))?.line;
  assert.equal(personalityWords(recap({})), null);
  assert.match(line('ghost', 1) ?? '', /^1 contribution that/);
  assert.match(line('serial-starter', 15) ?? '', /^You started 15 repositories. Number 16 /);
  assert.match(line('one-hit-wonder', 31, { busiest_days: { count: 40, dates: ['2026-03-04'] } }) ?? '', /^31% .* on March 4\. /);
  assert.match(line('backseat-driver', 80) ?? '', /^You left 80 reviews and opened no pull requests\. /);
  assert.match(line('backseat-driver', 80, { totals: { pull_requests: 1 } }) ?? '', /opened 1 pull request\. /);
});

test('repos created and still empty', () => {
  const line = (created: number, empty: number, finished = false) =>
    createdLine(recap({ totals: { repos_created: created }, empty_repos_created: empty, finished }));
  assert.equal(line(0, 0), null);
  assert.equal(line(15, 0), 'You started 15 this year. None are still empty.');
  assert.equal(line(15, 1), 'You started 15 this year. 1 is still empty.');
  assert.equal(line(1, 1), 'You started 1 this year. It’s still empty.');
  assert.equal(line(4, 2, true), 'You started 4 in 2026. 2 are still empty.');
  assert.equal(line(140, 9), 'You started 140 this year. At least 9 are still empty.');
  assert.equal(line(140, 0), 'You started 140 this year.');
});

test('the summary compares with last year', () => {
  const line = (now: number, before: number, finished = false) =>
    changeLine(recap({ totals: { contributions: now }, previous_totals: { contributions: before }, finished }));
  assert.equal(line(2019, 44), 'up from 44 by this day last year');
  assert.equal(line(3, 1200, true), 'down from 1,200 the year before');
  assert.equal(line(7, 7), 'the same as this day last year');
});

test('how long ago a recap was updated', () => {
  const now = new Date('2026-12-27T12:00:00Z');
  assert.equal(ago('2026-12-27T11:59:30+00:00', now), 'just now');
  assert.equal(ago('2026-12-27T12:00:05+00:00', now), 'just now'); // clocks can disagree
  assert.equal(ago('2026-12-27T11:59:00+00:00', now), '1 minute ago');
  assert.equal(ago('2026-12-27T09:01:00+00:00', now), '2 hours ago');
  assert.equal(ago('2026-11-27T12:00:00+00:00', now), '30 days ago');
});

test('song times keep two digits for the seconds', () => {
  assert.equal(clock(0), '0:00');
  assert.equal(clock(65.9), '1:05');
  assert.equal(clock(165), '2:45');
});

test('signed in, private work is already in the tiles', () => {
  const totals = { contributions: 100, commits: 95, private: 90 };
  assert.equal(madeOfLine(recap({ totals, includes_private: true })), 'The other 5 were a bit of everything else.');
  assert.equal(lastYearLine(recap({ includes_private: true })), 'No contributions by this day last year.');
  assert.equal(lastYearLine(recap({})), 'No public contributions by this day last year.');
  assert.equal(createdLine(recap({ totals: { repos_created: 3 }, empty_repos_created: null })), 'You started 3 this year.');
});

test('the ranking card picks their best one', () => {
  const totals = { contributions: 1978, pull_requests: 1 };
  const best = (rankings: Recap['rankings'], rest: Changes = {}) => bestRanking(recap({ totals, longest_streak: 41, rankings, ...rest }));
  assert.equal(best({}), null);
  assert.deepEqual(best({ active_days: 70, contributions: 80, longest_streak: 75 }), { percent: 80, thing: '1,978 contributions', than: 'more than' });
  assert.deepEqual(best({ contributions: 80, longest_streak: 81 }), { percent: 81, thing: 'A 41-day streak', than: 'longer than' });
  assert.equal(best({ active_days: 80, pull_requests: 80 })?.thing, '1 pull request');
  // their number includes private work, but the ranking does not
  assert.equal(best({ contributions: 80 }, { includes_private: true })?.thing, 'Your public contributions');
});

test('beating 80% is the top 20%', () => {
  assert.equal(topPercent(80), 'Top 20%');
  assert.equal(topPercent(99), 'Top 1%');
  assert.equal(topPercent(undefined), null);
});
