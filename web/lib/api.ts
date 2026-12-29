export type Totals = {
  contributions: number;
  commits: number;
  pull_requests: number;
  issues: number;
  reviews: number;
  private: number;
  repos_with_commits: number;
  repos_created: number;
};

export type Average = { name: string; average: number };

export type Personality =
  | 'backseat-driver' | 'enigma' | 'ghost' | 'good-samaritan' | 'hibernator' | 'one-hit-wonder'
  | 'one-repo-monogamist' | 'repo-butterfly' | 'serial-starter' | 'streak-goblin' | 'weekend-warrior' | 'wildcard';

export type Recap = {
  user: { login: string; avatar: string; years: number[] };
  start: string;
  end: string;
  finished: boolean;
  totals: Totals;
  previous_totals: Totals;
  empty_repos_created: number;
  longest_streak: number;
  busiest_days: { count: number; dates: string[] } | null;
  active_days: number;
  top_weekday: Average | null;
  top_month: Average | null;
  month_averages: Record<string, number>;
  top_repo: { name: string; commits: number } | null;
  languages: { name: string; color: string | null; percent: number }[];
  comparisons: { text: string; note: string }[];
  days: { date: string; count: number }[];
  personality: { name: Personality; value: number } | null; // the value is the number that earned it
  updated_at: string;
};

export type Problem = 'unknown' | 'bad-year' | 'limit' | 'busy' | 'down';

export type Result =
  | { ok: true; recap: Recap }
  | { ok: false; problem: Problem; retryAfter: number | null };

const PROBLEMS: Record<number, Problem | undefined> = {
  400: 'bad-year',
  404: 'unknown',
  422: 'unknown',
  429: 'limit',
  502: 'down',
  503: 'busy',
};

const failed = (problem: Problem, retryAfter: number | null = null): Result => ({ ok: false, problem, retryAfter });

// vercel overwrites this header, so visitors cannot fake their address
export function visitorAddress(headers: Headers): string {
  return headers.get('x-forwarded-for')?.split(',')[0].trim() ?? '';
}

// server only: this is where the api secret is sent
export async function getRecap(username: string, year: string | null, visitor: string): Promise<Result> {
  if (!/^[A-Za-z0-9-]{1,39}$/.test(username)) return failed('unknown');
  if (year !== null && !/^\d{4}$/.test(year)) return failed('bad-year');

  const url = new URL(`/users/${username}/recap`, process.env.API_URL ?? 'http://localhost:8000');
  if (year) url.searchParams.set('year', year);

  try {
    const response = await fetch(url, {
      headers: { 'X-API-Secret': process.env.API_SECRET ?? '', 'X-Visitor-IP': visitor },
      cache: 'no-store',
      redirect: 'error', // never pass the secret on to another address
      signal: AbortSignal.timeout(30_000),
    });
    if (response.ok) return { ok: true, recap: (await response.json()) as Recap };

    const problem = PROBLEMS[response.status];
    if (!problem) console.error(`recap failed: api returned ${response.status}`);
    return failed(problem ?? 'busy', Number(response.headers.get('retry-after')) || null);
  } catch (error) {
    console.error(`recap failed: ${error instanceof Error ? error.name : 'unknown error'}`);
    return failed('busy');
  }
}
