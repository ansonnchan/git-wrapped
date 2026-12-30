# Deploy

How to put Git Wrapped online for free. It has not been done yet, so expect to fix a step or two.

You need a free [Vercel](https://vercel.com) account and a free [Upstash](https://upstash.com) account.

1. **Create the database** on Upstash: a Redis database on the free plan, in AWS `us-east-1`, which is close to the API. Turn on eviction, so it drops old recaps when it is full. Copy its Redis address, which starts with `rediss://`.
2. **Create the API project** on Vercel from this repo, with the root directory `api`. Add these for Production only:

   | Name | Value |
   | --- | --- |
   | `GITHUB_TOKEN` | A classic GitHub token with no scopes |
   | `API_SECRET` | A new secret, from `openssl rand -hex 32` |
   | `CRON_SECRET` | The same value as `API_SECRET`. Vercel's weekly job sends it |
   | `REDIS_URL` | The address from step 1. It contains a password |

3. **Register a second GitHub OAuth app** for the live address, with `https://<website address>/auth/callback` as its callback. Keep the local one separate.
4. **Create the website project** from the same repo, with the root directory `web`. Add the values in `web/.env.example`, for Production only: `API_URL` is the API project's address, and `API_SECRET` is the same as in step 2.
5. **Check it:** open the website, look up a name twice (the second time should be quick), then sign in. In the API project's settings, run the `/keep-alive` cron job once and check that it succeeds.

If every recap fails, look at the API project's logs. `Redis failed` is followed by the reason, such as a wrong password or the monthly limit. `GitHub did not accept GITHUB_TOKEN` means it needs replacing.

To take it down, delete both Vercel projects and the Upstash database.
