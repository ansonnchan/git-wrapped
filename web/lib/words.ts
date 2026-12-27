import type { Recap } from './api';

export const number = (n: number) => n.toLocaleString('en-US');
export const count = (n: number, thing: string, things = `${thing}s`) => `${number(n)} ${n === 1 ? thing : things}`;

export const yearOf = (recap: Recap) => Number(recap.start.slice(0, 4));
export const yearLabel = (recap: Recap) => (recap.finished ? `${yearOf(recap)}` : `${yearOf(recap)} so far`);

export function dayName(date: string, month: 'long' | 'short') {
  return new Date(date).toLocaleDateString('en-US', { month, day: 'numeric', timeZone: 'UTC' });
}

/** Such as "Up 38%". Null when there is no change, or nothing to compare with. */
export function changeBadge(now: number, before: number) {
  const percent = before ? Math.round((now / before - 1) * 100) : 0;
  if (!percent) return null;
  const size = Math.abs(percent);
  return `${percent > 0 ? 'Up' : 'Down'} ${size < 1000 ? size : `${(size / 1000).toFixed(1)}k`}%`;
}

/** Such as "up from 12", for the smaller numbers. */
export function changeFrom(now: number, before: number, yearBefore: number) {
  if (now === before) return now ? `same as ${yearBefore}` : '';
  return `${now > before ? 'up' : 'down'} from ${number(before)}`;
}

export function lastYearLine(recap: Recap) {
  const before = recap.previous_totals.contributions;
  const when = recap.finished ? 'the year before' : 'by this day last year';
  return before ? `It was ${number(before)} ${when}.` : `No public contributions ${when}.`;
}

export function lastYearJoke(recap: Recap) {
  const now = recap.totals.contributions;
  const before = recap.previous_totals.contributions;
  return before && now >= before * 3 ? 'Slight escalation.' : null;
}

/** Explains the contributions that are not in the four tiles, so the card adds up to the total. */
export function madeOfLine({ totals }: Recap) {
  const rest = totals.contributions - totals.commits - totals.pull_requests - totals.issues - totals.reviews;
  if (rest <= 0) return totals.commits > totals.contributions / 2 ? 'Mostly commits.' : null;
  const mostly = (part: number) => (part >= rest ? '' : 'mostly ');
  const others = `The other ${rest === 1 ? 'one was' : `${number(rest)} were`}`;
  if (totals.private > rest / 2) return `${others} ${mostly(totals.private)}private. We didn’t ask.`;
  if (totals.repos_created > rest / 2) return `${others} ${mostly(totals.repos_created)}${rest === 1 ? 'a new repository' : 'new repositories'}.`;
  return `${others} a bit of everything else.`;
}

export function streakLine({ longest_streak: streak }: Recap) {
  if (streak < 2) return 'Never two in a row.';
  // any seven days in a row include a whole weekend
  return `${streak} of them were in a row.${streak >= 7 ? ' Weekends included.' : ''}`;
}

export function weekdayLine({ name, average }: { name: string; average: number }) {
  if (name === 'Saturday' || name === 'Sunday') return 'Weekends are for resting, allegedly.';
  return `${perDay(average)}, on average`;
}

/** Averages arrive rounded, so a quiet year can come through as 0. */
export const perDay = (average: number) => (average ? `${average} ${average === 1 ? 'contribution' : 'contributions'} a day` : 'Less than 0.1 contributions a day');

export function createdLine(recap: Recap) {
  const created = recap.totals.repos_created;
  if (!created) return null;
  const empty = recap.empty_repos_created;
  const started = `You started ${number(created)} ${recap.finished ? `in ${yearOf(recap)}` : 'this year'}.`;
  // the api only checks the first 100
  const atLeast = created > 100 ? 'At least ' : '';
  if (!empty) return atLeast ? started : `${started} ${created === 1 ? 'It isn’t empty.' : 'None are still empty.'}`;
  if (created === 1) return `${started} It’s still empty.`;
  return `${started} ${atLeast}${number(empty)} ${empty === 1 ? 'is' : 'are'} still empty.`;
}

export const perDayShort = (average: number) => (average ? `${average} a day` : '<0.1 a day');

/** Such as "up from 44 by this day last year", for the summary. */
export function changeLine(recap: Recap) {
  const now = recap.totals.contributions;
  const before = recap.previous_totals.contributions;
  const when = recap.finished ? 'the year before' : 'by this day last year';
  if (now === before) return `the same as ${recap.finished ? when : 'this day last year'}`;
  return `${now > before ? 'up' : 'down'} from ${number(before)} ${when}`;
}

export function ago(time: string, now: Date) {
  const minutes = Math.floor((now.getTime() - new Date(time).getTime()) / 60_000);
  if (minutes < 1) return 'just now';
  if (minutes < 60) return `${count(minutes, 'minute')} ago`;
  if (minutes < 60 * 24) return `${count(Math.floor(minutes / 60), 'hour')} ago`;
  return `${count(Math.floor(minutes / 60 / 24), 'day')} ago`;
}

/** 65 becomes 1:05. */
export const clock = (seconds: number) =>
  `${Math.floor(seconds / 60)}:${String(Math.floor(seconds % 60)).padStart(2, '0')}`;
