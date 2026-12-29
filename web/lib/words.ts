import type { Personality, Ranked, Recap } from './api';

export const number = (n: number) => n.toLocaleString('en-US');
export const count = (n: number, thing: string, things = `${thing}s`) => `${number(n)} ${n === 1 ? thing : things}`;

export const yearOf = (recap: Recap) => Number(recap.start.slice(0, 4));
export const yearLabel = (recap: Recap) => (recap.finished ? `${yearOf(recap)}` : `${yearOf(recap)} so far`);

/** Such as "tokenholic", or "owner/tokenholic" when the repo is not under their own name. */
export function repoName(fullName: string, login: string) {
  const [owner, name] = fullName.split('/');
  return owner.toLowerCase() === login.toLowerCase() ? name : fullName;
}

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
  return before ? `It was ${number(before)} ${when}.` : `No ${recap.includes_private ? '' : 'public '}contributions ${when}.`;
}

export function lastYearJoke(recap: Recap) {
  const now = recap.totals.contributions;
  const before = recap.previous_totals.contributions;
  return before && now >= before * 3 ? 'Slight escalation.' : null;
}

/** Explains the contributions that are not in the four tiles, so the card adds up to the total. */
export function madeOfLine({ totals, personality, includes_private: signedIn }: Recap) {
  const rest = totals.contributions - totals.commits - totals.pull_requests - totals.issues - totals.reviews;
  if (rest <= 0) return totals.commits > totals.contributions / 2 ? 'Mostly commits.' : null;
  const mostly = (part: number) => (part >= rest ? '' : 'mostly ');
  const others = `The other ${rest === 1 ? 'one was' : `${number(rest)} were`}`;
  // signed in, the tiles already count private work
  if (!signedIn && totals.private > rest / 2) {
    // the enigma's own card makes the same joke
    return `${others} ${mostly(totals.private)}private.${personality?.name === 'enigma' ? '' : ' We didn’t ask.'}`;
  }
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
  if (empty === null) return started;
  // the api only checks the first 100
  const atLeast = created > 100 ? 'At least ' : '';
  if (!empty) return atLeast ? started : `${started} ${created === 1 ? 'It isn’t empty.' : 'None are still empty.'}`;
  if (created === 1) return `${started} It’s still empty.`;
  return `${started} ${atLeast}${number(empty)} ${empty === 1 ? 'is' : 'are'} still empty.`;
}

const TITLES: Record<Personality, string> = {
  'backseat-driver': 'Backseat Driver',
  enigma: 'The Enigma',
  ghost: 'Ghost',
  'good-samaritan': 'Good Samaritan',
  hibernator: 'Hibernator',
  'one-hit-wonder': 'One-Hit Wonder',
  'one-repo-monogamist': 'One-Repo Monogamist',
  'repo-butterfly': 'The Repo Butterfly',
  'serial-starter': 'Serial Starter',
  'streak-goblin': 'Streak Goblin',
  'weekend-warrior': 'Weekend Warrior',
  wildcard: 'Wildcard',
};

/** The api picks the personality, so each line only repeats the number it was picked for. */
export function personalityWords({ personality, totals, busiest_days: busiest }: Recap) {
  if (!personality) return null;
  const { name, value } = personality;
  const lines: Record<Personality, string> = {
    'backseat-driver': `You left ${number(value)} reviews and opened ${totals.pull_requests ? count(totals.pull_requests, 'pull request') : 'no pull requests'}. Hands off the wheel, eyes on everything.`,
    enigma: `${value}% of your contributions were private. We won’t ask questions.`,
    ghost: `${count(value, 'contribution')} that we could see. The cabin creaked louder.`,
    'good-samaritan': `You opened ${number(value)} pull requests outside your own account. Your halo is in the mail.`,
    hibernator: `You went quiet for ${value} days, then came back. Bears do the same and nobody questions it.`,
    'one-hit-wonder': `${value}% of your year happened on ${busiest ? dayName(busiest.dates[0], 'long') : 'one day'}. We’d love to know what was in that coffee.`,
    'one-repo-monogamist': `${value}% of your public commits went to one repository. When’s the wedding?`,
    'repo-butterfly': `${number(value)} repositories got commits from you. You really do get around.`,
    'serial-starter': `You started ${number(value)} repositories. Number ${number(value + 1)} probably already has a name.`,
    'streak-goblin': `${value} days straight, weekends included. The streak must go on, apparently.`,
    'weekend-warrior': `${value}% of your contributions landed on weekends. We hope you at least enjoyed your weekdays.`,
    wildcard: 'We tried every label we have. None of them stuck.',
  };
  return { title: TITLES[name], line: lines[name] };
}

/** The number they beat the most people with. Null when none beats half. */
export function bestRanking(recap: Recap) {
  const { rankings, totals, includes_private: signedIn } = recap;
  // the first one wins a tie
  const things: Record<Ranked, string> = {
    contributions: count(totals.contributions, 'contribution'),
    pull_requests: count(totals.pull_requests, 'pull request'),
    active_days: count(recap.active_days, 'active day'),
    longest_streak: `A ${recap.longest_streak}-day streak`,
  };
  // signed in, the numbers include private work but the rankings do not
  const publicThings: Record<Ranked, string> = {
    contributions: 'Your public contributions',
    pull_requests: 'Your public pull requests',
    active_days: 'Your active days in public',
    longest_streak: 'Your public streak',
  };
  let best: { name: Ranked; percent: number } | null = null;
  for (const name of Object.keys(things) as Ranked[]) {
    const percent = rankings[name];
    if (percent && percent > (best?.percent ?? 0)) best = { name, percent };
  }
  if (!best) return null;
  return {
    percent: best.percent,
    thing: (signedIn ? publicThings : things)[best.name],
    than: best.name === 'longest_streak' ? 'longer than' : 'more than',
  };
}

/** Such as "Top 20%", for beating 80%. */
export const topPercent = (percent: number | undefined) => (percent ? `Top ${100 - percent}%` : null);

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
