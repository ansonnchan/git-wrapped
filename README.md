# GitHub Wrapped

Enter a GitHub username and get a yearly or monthly recap: contribution graph, totals, streaks, a personality, a sarcastic roast and a share card. No account needed.

**Status:** phase 0 (feasibility) is done. In phase 1A, the stats and a local API work; caching, the website and deployment are not built yet. All numbers are targets or estimates unless marked as measured.

## Product

A recap includes:

1. **Totals:** commits, pull requests, issues, reviews, repositories with commits, and repositories created (including how many are still empty)
2. **Patterns:** contribution graph, longest streak, active days, busiest days, most active weekday and month, daily averages, top repo and top languages
3. **Activity:** pull requests merged or closed, reviews given and repos starred
4. **Change:** each number compared with the previous period
5. **Fun comparisons:** such as "If every contribution were a page, you'd have read *The Great Gatsby* 11 times", chosen to suit the size of the number
6. **Personality and roast**
7. **Share card**
8. **Benchmark (phase 2):** how the numbers rank against a sample of active developers, such as "47 pull requests, more than 92% of active developers"

### Periods

- **Calendar year** is the main view, such as "2026 Wrapped". An unfinished year shows as "2027 so far". During January the site opens on last year, since the new one is nearly empty.
- **Calendar month** is the second view and gives people a reason to come back.
- **Year picker:** choose any year since the user joined GitHub, or earlier if they have older commits. An empty year shows a playful message and a link to the nearest active year.
- **Empty years:** hidden private work also looks empty, so say "No public contributions found" and keep the joke gentle, such as "Your GitHub was feeling a little shy." From phase 1B, invite the user to sign in to include private work. Only a signed-in user gets the harsher lines, such as "A remarkably productive year of doing absolutely nothing."
- Rankings start with 2026. Earlier years show the full recap without them, since ranking them would mean crawling those years for the whole sample.
- An unfinished period is compared with the same number of days in the previous one.
- Periods start and end in UTC.

Everything works anonymously. GitHub sign-in is optional and only adds private contributions to the counts and calendar.

### Personalities

Code assigns the personality and the AI only writes the roast, so results stay consistent. These thresholds are starting guesses for a monthly recap; yearly ones need their own values:

| Personality | Starting rule |
| --- | --- |
| Good Samaritan | 5+ PRs to repos they don't own |
| Coding Ninja | Known private work above 50% of contributions |
| Weekend Warrior | Over half of activity on weekends |
| Streak Goblin | 14+ day streak |
| Repo Hopper | Commits in 6+ repos |
| One-Repo Monogamist | 90%+ of commits in one repo |
| Ghost | Fewer than 3 contributions |

Check Ghost first, then rank the others by how far each passes its threshold. Once the benchmark exists, replace guesses with percentiles where possible, such as "top 5% for weekend share".

## Architecture

```text
Browser
   |
   v
Next.js on Vercel ---- demo mode ----> saved example recaps (JSON)
   |
   v
FastAPI on AWS Lambda ----> DynamoDB (cache, share links, limits, percentiles)
   |-- on cache miss -----> GitHub GraphQL
   |-- for the roast -----> LLM API --> fact check --> template fallback

Phase 2: benchmark

EventBridge --> SQS --> crawler Lambda --> GitHub GraphQL
                 |            |
                 v            v
        dead-letter queue     S3 (Parquet) --> DuckDB job --> percentiles in DynamoDB
```

| Part | Choice | Why |
| --- | --- | --- |
| Website | Next.js, TypeScript, Vercel | Stays online after the AWS account closes |
| API and workers | Python, FastAPI, AWS Lambda | One language for the API, crawler and analytics |
| Database | DynamoDB | Mostly key lookups; has atomic updates and automatic expiry |
| Crawl jobs | SQS and EventBridge | Retries, dead-letter queue and scheduling |
| Raw benchmark data | S3 as Parquet | Too large and analytical for DynamoDB |
| Analysis | DuckDB | Reads Parquet directly, with no cluster to run |
| Infrastructure | Terraform and GitHub Actions | Repeatable setup and deploys |

The browser only talks to Next.js, which forwards requests to the API. This keeps sign-in cookies on one domain.

## GitHub data

Use GraphQL `contributionsCollection` for the daily calendar, totals, commits by repository and private count ([reference](https://docs.github.com/en/graphql/reference/users)).

**Limits** ([GitHub docs](https://docs.github.com/en/graphql/overview/rate-limits-and-query-limits-for-the-graphql-api)): 5,000 points an hour per user, plus secondary limits of 100 concurrent requests, 2,000 GraphQL points a minute and 60 seconds of GraphQL CPU time a minute. CPU time looks like the tightest: in phase 0, back-to-back requests were blocked after about 30 seconds while using few points.

**What the numbers mean** ([contribution rules](https://docs.github.com/en/account-and-profile/reference/profile-contributions-reference)):

- Commits count on the default branch or `gh-pages`, not in forks, with a linked email.
- Without sign-in, private work shows only as counts, and only if the user publishes it. Zero does not prove there is none.
- With `read:user` sign-in, private work is included in the normal totals and calendar, even if the user hides it on their profile. The separate private count becomes 0, so work out the private share by comparing with the signed-out result.
- Joining GitHub adds 1 to the calendar on that day. Subtract it before working out streaks, Ghost or who is active.
- Commits by repository cover at most 100 repos, so breakdowns for very busy accounts can be incomplete.
- Commit timezones vary, so weekend labels are approximate.
- Pull request outcomes, reviews and stars cover the latest 100 of each, and load after the main recap because they are slower. Dismissed reviews no longer show their original verdict.
- Languages use each repo's percentage breakdown, weighted by the user's commits there. This describes the repos, not the lines the user wrote.

## Data and caching

| DynamoDB record | Key | Contents |
| --- | --- | --- |
| Recap cache | GitHub ID, period, start date | Stats, personality, roast, prompt version, expiry |
| Username lookup | Lowercase username | GitHub ID, avatar, expiry |
| Shared recap | Random share ID | Snapshot the user chose to share |
| Fetch lock | Lowercase username, period, start date | Short expiry |
| Rate limits and quota | Visitor or global key | Remaining allowance, last refill |
| Visitor | Random anonymous ID | First seen date, used to count people |
| Percentiles | Metric, period, start date | Percentile breakpoints and sample size |

- **Expiry:** 1 hour for the current month or year and 30 days for finished ones, since old data can still change slightly. A period keeps the 1 hour expiry until 2 days after it ends, so late contributions are not missed for a month. Shared recaps stay until the user removes them or the project shuts down. An expired recap is simply fetched from GitHub again. DynamoDB deletes expired items late, so check the expiry time on every read.
- **Coalescing:** a conditional write takes the fetch lock, so simultaneous requests for one recap cause a single GitHub fetch. It uses the username because the GitHub ID is not known until the first fetch finishes.
- **Fallback:** show stale data if GitHub fails, and wait 30 seconds before trying that recap again. Remember unknown usernames for 10 minutes.
- **Quota pause:** stop new fetches for everyone when GitHub's allowance runs low or it asks us to slow down. Cached recaps keep working.

## Benchmark

The benchmark follows the same group of active developers over time.

1. **Pick** random GitHub account IDs. Popular repos would bias the sample towards unusually active people.
2. **Filter** out organizations, bots and accounts with no visible contributions in the last 12 months.
3. **Refresh** the same developers every week, so current month and year rankings stay up to date. Request 20 developers per query and split any batch that fails. Start on Sunday at 11 pm Eastern, when traffic should be low. Visitors keep seeing the last finished rankings until the new ones are ready.
4. **Replace** inactive developers and add new accounts every month.
5. **Compare** visitors only with developers who were active in the same period, using publicly visible counts on both sides.

The target is 50,000 developers, built to 10,000 first to check that long crawls hold up. For a random sample, 5,000 gives about a 1.4 point margin of error at the 50th percentile and 50,000 gives about 0.4.

**Phase 0 results** (measured December 2026, before building anything):

- One recap query costs 1 point and took 0.5 to 4.5 seconds, depending on how busy the account is.
- A query for 20 developers also costs 1 point and took about 5 seconds. Queries for 30 or more often failed.
- 11.9% (plus or minus 1.7 points) of 1,366 random users were active in the last 12 months.
- From these, using at most half of GitHub's limits, 50,000 developers should take about 23 hours to find and 7 hours a week to refresh. These are estimates: the longest test ran for under 8 minutes.

Half of the active users had 9 or fewer contributions, so high rankings may be easy to reach. Decide in phase 2 whether "active" needs a higher bar.

**The hard part is sharing one GitHub quota.** Live visitors and the crawler draw from the same hourly budget. The limiter tracks request time as well as points and reserves half of each for visitors. The crawler pauses when only that reserve remains. The crawler never uses a signed-in visitor's token.

GH Archive was considered and rejected. One sampled day fell from about 2.06 GB in September 2025 to 0.12 GB in December 2026, and [others report missing events](https://github.com/igrigorik/gharchive.org/issues/326).

## AI roast

The model receives computed stats and returns a short structured result. It never calculates anything.

```json
{"headline": "...", "roast": ["...", "...", "..."], "compliment": "..."}
```

- Check the response against a schema, then reject it if it contains a number that is not in the stats.
- Fall back to a template if the model fails, the check fails or the free quota is spent.
- Roast habits only, never identity, appearance or ability.
- Include a "long way to go" line worked out by code, such as "At this rate, you'll finish the Library of Alexandria in 20 years".
- Leave out repo names, bios and commit messages: anyone can write instructions into them.
- Keep a test set of stat profiles and measure the incorrect-claim rate when the prompt changes.

## Privacy and security

- Request basic read access at sign-in, never the `repo` permission, which also grants write access.
- Keep the visitor's GitHub token in an encrypted, HTTP-only, short-lived cookie, never in the database.
- Never put private results in the public cache. Save them only if the user chooses to share.
- Keep server secrets out of the browser and the repo.
- Read public data with a GitHub token that has no scopes, so it cannot see private repos.
- Validate usernames and pass them as GraphQL variables.
- Let people remove their cached recap and opt out of the benchmark.

## Cost and shutdown

The project should cost $0 while AWS credits last. New accounts get [up to $200 in credits](https://aws.amazon.com/about-aws/whats-new/2025/07/aws-free-tier-credits-month-free-plan/), and the free plan [ends after 6 months or when credits run out](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/free-tier-plans.html).

- Create the AWS account only when ready to deploy.
- Set budget alerts and limit how many crawlers run at once. Alerts warn about spending but do not stop it.
- Before the plan ends, record a 60 to 90 second demo and save the load test results and dashboard screenshots in this repo.
- Then switch the Vercel site to demo mode. It uses saved recaps and share cards, so the link keeps working without AWS.

## Phases

Each phase is built in its own session and ends with something to show.

| Phase | Build | Done when |
| --- | --- | --- |
| **0. Feasibility** | Test GraphQL cost (including past years), batch size, share of active accounts and what sign-in reveals | Results are written down and the sample target is set |
| **1A. Recap** | Yearly and monthly stats, year picker, contribution graph, fun comparisons, caching, quota pause, Terraform and deployment | Anyone can open the site and get a recap |
| **1B. Fun and sharing** | Personality, roast, share card, optional sign-in and visitor rate limits | Friends can use it and share cards |
| **2. Benchmark** | Crawler, queue, quota limiter, S3 data and percentiles | Recaps show rankings from a fresh sample |
| **3. Prove it** | Friend comparison, load tests, dashboard, demo mode and demo video | Metrics below have real numbers |

## Testing and metrics

- Unit tests for streaks, period boundaries, timezones and personality rules.
- Integration tests against recorded GitHub responses.
- Load tests against a fake GitHub and fake AI, so no quota or money is spent.

| Metric | Shows |
| --- | --- |
| p95 response time, cached and uncached, with the crawler on and off | Visitors stay fast during crawls |
| Developers sampled and refreshed each week | Pipeline scale |
| GitHub points per profile | Quota efficiency |
| Cache hit rate and duplicate fetches avoided | Caching and coalescing work |
| Incorrect AI claims, before and after the fact check | Roast reliability |
| Distinct visitors and shares | Real use |

## Later extensions

- Lines of code written. This needs about one request per 100 commits and counts generated files, so it may never be practical
- Saved recap history, stored in DynamoDB under the GitHub ID of a signed-in user
- Roast intensity: gentle, normal or brutal
- README badge showing the current personality
- Team recaps and awards, such as Friday Deployer
- Narrator voice mode that reads the roast
- Scheduled email or Discord recaps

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
