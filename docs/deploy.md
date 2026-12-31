# Deploy

How [my-git-wrapped.vercel.app](https://my-git-wrapped.vercel.app) was put online for free, on December 30, 2026.

You need a free [Vercel](https://vercel.com) account and a free [Upstash](https://upstash.com) account. Don't add a payment method to Upstash: it [moves the free database to a paid plan](https://upstash.com/docs/redis/overall/billing).

1. **Create the database** on Upstash: a Redis database on the free plan, in AWS N. Virginia (`us-east-1`), which is close to the API. Turn on eviction, so it drops old recaps when it is full. Copy its Redis address, which starts with `rediss://`.
2. **Create the API project** on Vercel from this repo, with the root directory `api`. Add these for Production only:

   | Name | Value |
   | --- | --- |
   | `GITHUB_TOKEN` | A classic GitHub token with no scopes |
   | `API_SECRET` | A new secret, from `openssl rand -hex 32` |
   | `CRON_SECRET` | The same value as `API_SECRET`. Vercel's weekly job sends it |
   | `REDIS_URL` | The address from step 1. It contains a password |

3. **Check the API.** Its address should answer `forbidden`. This asks for `API_SECRET` without showing it, and should print `"ok"` and `200`, which means the secret and the database both work:

   ```bash
   read -rs 's?Secret: '; printf 'x-api-secret: %s' "$s" | curl -s -w '\n%{http_code}\n' -H @- https://<api address>/keep-alive; unset s
   ```

4. **Create the website project** from the same repo, with the root directory `web`. Add these from `web/.env.example`, for Production only: `API_URL` is the API project's address, starting with `https://`, `API_SECRET` is the same as in step 2, and `SESSION_SECRET` is another new secret. The site now works, without sign-in.
5. **Turn on sign-in.** Register a second GitHub OAuth app, with `https://<website address>/auth/callback` as its callback. Keep the local one separate. Add `GITHUB_CLIENT_ID` and `GITHUB_CLIENT_SECRET` to the website project, then redeploy it, since new values only reach new deployments.
6. **Check the site:** look up a name twice (the second time should be quick), then sign in and out.

After this, every push to `main` updates both projects. Vercel calls `/keep-alive` every Monday between 12:00 and 13:00 UTC.

If every recap fails, look at the API project's logs. `Redis failed` is followed by the reason, such as a wrong password or the monthly limit. `GitHub did not accept GITHUB_TOKEN` means it needs replacing.

If the whole site is down, check whether Vercel paused it for going over the free limits. It [may not come back on its own](https://vercel.com/docs/limits/fair-use-guidelines).

To take it down, delete both Vercel projects, the Upstash database, the live OAuth app and the GitHub token.

## Sign-in on your own computer

[Register an OAuth app](https://github.com/settings/applications/new) with `http://localhost:3000/auth/callback` as its redirect URI, copy `web/.env.example` to `web/.env.local` and fill in the last three values.
