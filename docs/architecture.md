# Architecture

How Git Wrapped works. See [design](design.md) for the product rules and [deploy](deploy.md) for putting it online.

## Overview

```text
Browser
   |
   v
Next.js on Vercel ---- demo mode ----> saved example recaps (JSON)
   |
   v
FastAPI on Vercel --------> DynamoDB on AWS (cache, limits)
   |-- on cache miss -----> GitHub GraphQL

Benchmark (run once)

find people (own computer) --> SQS --> crawler Lambda --> GitHub GraphQL
                                |            |
                                v            v
                       dead-letter queue     S3 --> own computer --> percentiles file in the repo
```

| Part | Choice | Why |
| --- | --- | --- |
| Website | Next.js, TypeScript, Vercel | Free, and pauses instead of charging when it gets too much traffic |
| API | Python, FastAPI, Vercel | Same, as a second Vercel project from the `api` folder |
| Benchmark crawler | Python, AWS Lambda | Runs once, then is deleted. Shares code with the API |
| Database | DynamoDB | Mostly key lookups; has atomic updates and automatic expiry. A fixed 25 reads and 25 writes a second stays in the always free allowance |
| Crawl jobs | SQS | Hours of work do not fit in one 15 minute Lambda run; has retries and a dead-letter queue |
| Raw benchmark data | S3, then SQLite on one computer | Small, and only needed until the percentiles are worked out |
| Infrastructure | Terraform and GitHub Actions | Repeatable setup and deploys |

Terraform creates the table, the API's access to it and a budget alert. GitHub Actions runs the tests, and Vercel deploys.

**Costs are capped by design**, so a forgotten site cannot run up a bill. Too much traffic gets errors: Vercel's free plan pauses, and DynamoDB refuses requests over its fixed rate. A saved recap is about 20 KB, so that allows roughly one new recap a second for long stretches, and more in short bursts.

**No permanent AWS key.** Vercel gives each request a short-lived token ([OIDC](https://vercel.com/docs/oidc)), which the API swaps for temporary access to the one table. AWS only accepts it from the live version of the `git-wrapped-api` project. The API reads the token only after checking the shared secret.

The browser only talks to Next.js, which forwards requests to the API. This keeps sign-in cookies on one domain. Next.js reads the API's address and secret from `API_URL` and `API_SECRET`, and takes the visitor's address from `X-Forwarded-For`, which [Vercel overwrites](https://vercel.com/docs/headers/request-headers) so it can't be faked.

## GitHub data

Use GraphQL `contributionsCollection` for the daily calendar, totals, commits by repository and private count ([reference](https://docs.github.com/en/graphql/reference/users)).

**Limits** ([GitHub docs](https://docs.github.com/en/graphql/overview/rate-limits-and-query-limits-for-the-graphql-api)): 5,000 points an hour per user, plus secondary limits of 100 concurrent requests, 2,000 GraphQL points a minute and 60 seconds of GraphQL CPU time a minute. CPU time looks like the tightest: in phase 0, back-to-back requests were blocked after about 30 seconds while using few points.

**What the numbers mean** ([contribution rules](https://docs.github.com/en/account-and-profile/reference/profile-contributions-reference)):

- Commits count on the default branch or `gh-pages`, not in forks, with a linked email.
- Without sign-in, private work shows only as counts, and only if the user publishes it. Zero does not prove there is none.
- With `read:user` sign-in, private work is included in the normal totals and calendar, even if the user hides it on their profile. The separate private count becomes 0, so work out the private share by comparing with the signed-out result. That can be up to an hour old, so very recent public work may briefly count as private. New private repos are counted, but arrive as `null`.
- Joining GitHub adds 1 to the calendar on that day. We count it, like the profile page does, but a year with nothing else is still empty. Leave it out when deciding who is active for the benchmark.
- Commits by repository cover at most 100 repos, so breakdowns for very busy accounts can be incomplete.
- Commit timezones vary, so weekend labels are approximate.
- Calendar days follow US time unless the request has a `Time-Zone: UTC` header, so the API sends it. The benchmark must too, or streak and active day rankings will not match. Without it, one account's longest streak was 48 instead of the 82 on its profile page.
- Totals can be slightly below GitHub's profile page: 0 to 1.4% on the accounts checked, never above. The missing part is reviews: the API leaves out some on the user's own pull requests, and some repeat reviews. We leave it, because adding the first kind takes about 4 to 20 more requests per recap and closes only about half the gap, and the page's rule for the second is unknown.
- Pull request outcomes, reviews and stars cover the latest 100 of each, and have their own route because they are slower. The website does not use it. Dismissed reviews no longer show their original verdict.
- Pull requests by repository also cover at most 100 repos, so the count behind Good Samaritan can be low for very busy accounts. Asking for them added up to about 1.5 seconds for the busiest account tested.
- Languages use each repo's percentage breakdown, weighted by the user's commits there. This describes the repos, not the lines the user wrote.

## Data and caching

| DynamoDB record | Key | Contents |
| --- | --- | --- |
| Recap cache | GitHub ID, period, start date | Stats, personality, expiry |
| Activity cache | GitHub ID, period, start date | Stars, pull request outcomes, reviews, expiry |
| Username lookup | Lowercase username | GitHub ID, avatar, years to show, expiry |
| Fetch lock | Same key as the record being fetched | Short expiry |
| Quota pause | One global key | Expiry |
| Visitor limits | Hashed IP address | When their allowance is full again |
| Visitor | Random anonymous ID | First seen date, used to count people |

- **Expiry:** 1 hour for the current month or year and 30 days for finished ones, since old data can still change slightly. A period keeps the 1 hour expiry until 2 days after it ends, so late contributions are not missed for a month. An expired recap is fetched from GitHub again. DynamoDB deletes old items late, so check the expiry time on every read. Username lookups last 1 day, so a renamed account or a new year shows up quickly.
- **Personality and rankings:** worked out when a recap is fetched and saved with it. After changing a cutoff or `rankings.json`, raise `VERSION` in `api/app/cache.py`, or saved recaps keep the old result.
- **Coalescing:** a conditional write takes the fetch lock, so simultaneous requests for one recap cause a single GitHub fetch.
- **Fallback:** show stale data if GitHub fails, and wait 30 seconds before trying that recap again. Expired data is kept for 7 more days for this, and each recap says when it was last updated. Remember unknown usernames for 10 minutes.
- **While refreshing:** if an expired recap is already being fetched, show the old one instead of making others wait.
- **Database down:** return an error instead of calling GitHub directly, since the cache and lock are what protect GitHub's limits.
- **Quota pause:** stop new fetches for everyone when GitHub refuses a request or fewer than 100 points are left. Wait as long as GitHub says, or at least a minute. Cached recaps keep working.
- **Visitor limits:** each visitor gets 30 new fetches, refilled at one a minute. A first look at someone takes up to 3. Cached recaps are free. Visitors are told apart by IP address, so people on one shared network share an allowance.
- **Logs:** one line per request with the route, status, time, cache result and GitHub calls, but no usernames or addresses.

## Benchmark

A one-off crawl of 2026, frozen as a file in the repo, so rankings do not depend on AWS.

1. `benchmark/find.py` checks random account numbers until 50,000 people have a contribution in 2026, not counting joining GitHub. Popular repos would favour unusually active people.
2. `benchmark/pipeline.py send` puts them in the queue, 20 people per message. All messages share one group in a FIFO queue, so only one runs at a time and GitHub's limits are respected.
3. The crawler Lambda (`benchmark/collect.py`) saves each batch to S3: daily counts, commits, pull requests, issues, reviews and private count. Everyone's numbers end on the same day.
4. `benchmark/pipeline.py download` copies the results back. `pipeline.py here` does the collecting without AWS.
5. `benchmark/percentiles.py` works out what it takes to beat 50% to 99% of active people, for each day of 2026, and saves it as `api/app/rankings.json`. An unfinished year can then be compared with the same point in 2026. Pull requests only have a yearly total, so they are for whole years.

Active means at least one contribution a month so far, so 12 for a whole year, not counting joining GitHub.

- **Pacing:** rest as long as each request took, wait when GitHub refuses, and leave half of the hourly points for visitors.
- **Failures:** a batch that is too heavy is split in half. Someone who still fails is recorded, since quietly losing very busy people would skew the rankings. SQS tries a batch twice, then sets it aside.
- **Cost:** at most two tries of 5 minutes for 2,500 batches, which stays inside Lambda's free allowance. A budget also cuts off the crawler's permissions at $1, but cost numbers can be many hours late.
- **Privacy:** only account numbers and counts are kept, never usernames. The raw data stays out of the repo.
- `infra/crawl` is separate from the live site's Terraform, so it can be destroyed after the crawl.

## Sign-in

1. `/auth/login` sends the visitor to GitHub with a `state` and a PKCE challenge, and keeps both secrets in a 10 minute encrypted cookie.
2. `/auth/callback` checks the `state`, swaps the code for a token and puts it in an encrypted cookie for 8 hours. Its page tells the first tab where to go, using a `BroadcastChannel`, then closes itself.
3. Next.js sends the token to the API only for the visitor's own recap. The API also asks GitHub whether the token belongs to that person (`isViewer`).
4. The API fetches the public and private recaps at the same time. The private one is fetched on every visit, which took about 2 seconds for one real account.
5. `/auth/logout` deletes the cookie and cancels the token at GitHub.

- If GitHub refuses a visitor's token, only that visitor is affected. It never pauses fetches for everyone.
- If the private recap fails, the visitor sees their public one, with a note. If the token was cancelled at GitHub, they are asked to sign in again instead.
- Without the three settings in `web/.env.example`, the sign-in link is hidden.
- Use a separate OAuth app for the live site, so a leaked local secret cannot be used there.

## Privacy and security

- Request basic read access at sign-in, never the `repo` permission, which also grants write access.
- Keep the visitor's GitHub token in an encrypted, HTTP-only, short-lived cookie, never in the database.
- Never put private results in the public cache, or save them anywhere else.
- Keep server secrets out of the browser and the repo.
- Read public data with a GitHub token that has no scopes, so it cannot see private repos.
- Accept requests only from our website, using a shared secret. This also makes the visitor address it sends trustworthy.
- Validate usernames and pass them as GraphQL variables.
- Let people remove their cached recap and opt out of the benchmark.
