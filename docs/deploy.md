# Deploy

How to put Git Wrapped online for free. It has not been done yet, so expect to fix a step or two.

You need a free [Vercel](https://vercel.com) account, an AWS account with `aws login` set up, and Terraform.

1. **Find your Vercel team name.** Open the Vercel dashboard. It is the first part of the address: `vercel.com/<team>`.
2. **Create the database.** In `infra`, copy `terraform.tfvars.example` to `terraform.tfvars` and fill it in. Then run `terraform init` and `terraform apply`. It prints a `role_arn`.
3. **Create the API project** on Vercel from this repo:
   - Name it exactly `git-wrapped-api`, because AWS checks the name.
   - Set the root directory to `api`.
   - Add these for Production only:

   | Name | Value |
   | --- | --- |
   | `GITHUB_TOKEN` | A classic GitHub token with no scopes |
   | `API_SECRET` | A new secret, from `openssl rand -hex 32` |
   | `TABLE_NAME` | `git-wrapped` |
   | `AWS_ROLE_ARN` | The `role_arn` from step 2 |

4. **Register a second GitHub OAuth app** for the live address, with `https://<website address>/auth/callback` as its callback. Keep the local one separate.
5. **Create the website project** from the same repo, with the root directory `web`. Add the values in `web/.env.example`, for Production only: `API_URL` is the API project's address, and `API_SECRET` is the same as in step 3.
6. **Check it:** open the website, look up a name twice (the second time should be quick), then sign in.

If every recap fails, look at the API project's logs. `DynamoDB failed` is followed by the reason: `AccessDenied` usually means the project name, team name or role does not match, and `ProvisionedThroughputExceededException` means too many visitors at once. `GitHub did not accept GITHUB_TOKEN` means it needs replacing.

To take it down, delete both Vercel projects and run `terraform destroy` in `infra`.
