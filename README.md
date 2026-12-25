# GitHub Wrapped technical ideas
 
Dec 25, 2026 · @Anson
 
## The product and version one
 
Type a GitHub username and get a weekly or monthly recap, a contribution graph, a personality and a sarcastic roast. No signup. The engineering question behind it: how do you serve many users on a limited API quota?
 
| Scope | Includes |
| --- | --- |
| Version one | Username search, contribution graph, week and month recap, personality, AI roast, share card |
| Version two | Team recap, compare two users, history of past recaps |
| Later | GitHub sign-in for private detail, scheduled email or Discord recaps |
 
Likely users: the person looking themselves up, friends comparing, hackathon teams, and recruiters trying your demo.
 
## Features and personalities
 
The recap covers commits, pull requests, top repos, languages, streaks and busiest day, each compared with the previous period. Code assigns the personality and the AI only writes the roast, so results stay consistent. The thresholds below are starting guesses to tune.
 
| Personality | Starting rule |
| --- | --- |
| Good Samaritan | 5+ PRs to repos they don’t own |
| Coding Ninja | Visible private count above 50% of contributions |
| Weekend Warrior | Over half of activity on weekends |
| Streak Goblin | 14+ day streak |
| Repo Hopper | Commits in 6+ repos |
| One-Repo Monogamist | 90%+ of commits in one repo |
| Ghost | Fewer than 3 contributions |
 
Check Ghost first, then rank the others by how far each passes its threshold.
 
Extra feature ideas:
 
- Roast intensity: gentle, normal or brutal
- README badge showing this week’s personality
- Versus mode for two usernames
- Team awards, such as Friday Deployer
- Narrator voice mode that reads the roast
 
## Architecture and stack choices
 
Start with one Next.js app and Supabase; add a separate worker only when slow jobs demand it.
 
```text
Browser (username, period)
    |
    v
Next.js server (rate limit, stats, rules)
    |-- reads and writes --> Supabase Postgres (cache, limits, jobs)
    |-- when stale --------> GitHub GraphQL
    |-- for the roast -----> LLM API
```
 
| Decision | Recommended | Alternative and trade-off |
| --- | --- | --- |
| Framework | Next.js, TypeScript | React with a Go API: shows more backend, takes longer |
| Database | Supabase Postgres | Neon: also Postgres. SQLite: awkward on serverless |
| Cache and limits | Postgres | Redis: faster counters, one more service |
| Hosting | Vercel | Fly.io or Railway: easier long-running workers |
| Graph | Own SVG grid | Heatmap library: quicker, less control |
| Share card | Server-generated image | Browser screenshot: simpler, inconsistent |
| Freshness | Refresh on visit | Scheduled refresh: spends quota on idle users |
 
## GitHub data: approaches and limits
 
Use GraphQL `contributionsCollection` for the core numbers: it has the daily calendar, PR totals, commits by repository and the private count ([reference](https://docs.github.com/en/graphql/reference/users)).
 
| Source | Good for | Weakness |
| --- | --- | --- |
| GraphQL | Calendar, totals, top repos in few calls | Needs a token, costs points |
| REST events | Recent activity detail | Partial history, not reliable for totals |
| Scraping the profile page | Nothing we need | Brittle, avoid |
| GH Archive | Large-scale public event analysis | Far more data work than version one needs |
 
**Limits** ([GitHub docs](https://docs.github.com/en/graphql/overview/rate-limits-and-query-limits-for-the-graphql-api)): a personal access token gets 5,000 points an hour. Secondary limits include 100 concurrent requests and 2,000 GraphQL points a minute. Requests over 10 seconds are cut off.
 
**What the numbers mean** ([contribution rules](https://docs.github.com/en/account-and-profile/reference/profile-contributions-reference)):
 
- Commits count on the default branch or `gh-pages`, not in forks, with a linked email.
- Private work shows only as daily counts, and only if the user publishes it. Zero does not prove there is none.
- Commit timezones vary, so weekend and night-owl labels are approximate.
 
**Languages:** weight each active repo’s language mix by the user’s commits there. This estimates the repos, not the lines the user wrote.
 
## Data model and caching
 
Store daily counts and compute recaps from them, so weekly and monthly views share one source.
 
| Table | Key columns |
| --- | --- |
| `users` | GitHub id, login, avatar, last\_fetched\_at |
| `daily_activity` | user\_id, date, contributions |
| `recaps` | user\_id, period, start\_date, stats JSON, personality, roast, prompt\_version |
| `jobs` | type, dedupe\_key, status, attempts, run\_after, locked\_until |
| `rate_limits` | key, window\_start, count |
 
Key users by GitHub id, since logins can change. Top repos and PR counts are per period, so keep them in the recap’s stats JSON.
 
| Caching approach | Behaviour | Verdict |
| --- | --- | --- |
| Fixed expiry | Refetch everything after N hours | Simplest, start here |
| Stale-while-revalidate | Show old data, refresh behind it | Add second |
| Incremental | Refetch only recent days | Add third, recheck old days weekly |
 
Starting expiry: 1 hour for the current period, 24 hours for finished ones. A year of calendar data covers most streaks; show longer ones as 365+.
 
## Rate limiting, jobs and reliability
 
Protect two budgets: GitHub points and AI spend.
 
| Rate limit method | How it works | Trade-off |
| --- | --- | --- |
| Fixed window | Count per minute or hour | Easiest, allows bursts at boundaries |
| Sliding window | Weighs the previous window | Smoother, slightly more logic |
| Token bucket | Refilling allowance | Allows controlled bursts, good final choice |
 
- **Per visitor:** limit uncached lookups more tightly than cached page views.
- **Global:** read GitHub’s remaining-quota headers and serve only cached data when low.
- **Coalescing:** a unique `dedupe_key` on active jobs means one fetch per user and period.
- **Jobs:** claim with `FOR UPDATE SKIP LOCKED`, set a lease, retry with backoff, give up after 3 tries.
- **Fallbacks:** stale data if GitHub fails; a template roast if the AI fails or the daily budget is spent.
 
| Where jobs run | Choose when |
| --- | --- |
| Inside the request | Version one: fetches are quick |
| Scheduled function | Small backlog, delay is fine |
| Separate worker process | You need steady throughput and retries |
 
## AI roast design
 
The model receives computed stats and returns a short structured result. It never calculates anything.
 
```json
{"headline": "...", "roast": ["...", "...", "..."], "compliment": "..."}
```
 
| Approach | Pros | Cons |
| --- | --- | --- |
| Templates only | Free, instant, predictable | Gets repetitive |
| AI only | Varied | Costs money, can fail or misfire |
| AI with template fallback | Varied and reliable | Two paths to maintain; recommended |
 
- Use a small, cheap model and check the response against a schema.
- Cache by user, period, stats and prompt version.
- Roast habits only, never identity, appearance or ability.
- Leave repo names, bios and commit messages out of version one: anyone can write instructions into them.
- Build a small test set of stat profiles and review outputs when the prompt changes.
 
## Security, testing and metrics
 
**Security**
 
- Keep the GitHub token, AI key and Supabase service key on the server only.
- Turn on Supabase row level security so browsers cannot write to the cache.
- Validate usernames and pass them as GraphQL variables.
- Offer a way to remove a profile’s cached page.
 
**Testing**
 
- Unit tests for streaks, period boundaries, timezones and personality rules.
- Integration tests against recorded GitHub responses.
- Load test against a fake GitHub and fake AI, so no quota or money is spent.
 
| Metric to report | Shows |
| --- | --- |
| p95 response time, cached and uncached | Performance |
| Cache hit rate | Caching works |
| GitHub points per recap | Quota efficiency |
| Duplicate fetches avoided | Coalescing works |
| AI cost per 1,000 recaps | Cost awareness |
| Weekly users and shares | Real use |
 
## Build plan
 
Each step ends with something you can show.
 
1. Username to contribution graph, deployed.
2. Weekly and monthly stats, with unit tests.
3. Supabase cache with fixed expiry.
4. Personality rules and template roast.
5. AI roast with fallback and budget cap.
6. Rate limiting and request coalescing.
7. Share card, then invite users.
8. Load test, stale-while-revalidate, and record the metrics.
 
## Other product ideas
 
These are alternatives I would like to see, not additions to version one. I have not checked what already exists.
 
| Idea | What it does | Hard engineering part |
| --- | --- | --- |
| PR Waiting Room | Shows a team which reviews are stuck and nudges people | Webhooks, idempotency, notifications |
| Flaky Test Detective | Finds tests that pass and fail on the same code | Ingesting CI results, statistics |
| Deploy Diary | Links deploys to errors and likely commits | Event correlation |
| README Time Machine | Checks whether setup instructions still work | Sandboxed execution, job queue |
| API Change Watcher | Alerts when a dependency’s API spec breaks | Scheduled fetching, diffing |
| Terminal Narrator | Turns English into commands, with sarcastic safety warnings | Risk detection, accuracy testing |
| Hackathon Matchmaker | Pairs teammates by skills and interests | Matching, realtime chat |
 
My pick among these is **PR Waiting Room**: teams feel the problem, and it needs solid backend work. It does require real teams to install it.
 
