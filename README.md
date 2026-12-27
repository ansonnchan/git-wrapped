<div align="center">

<img src="public/mascot/mascot-main.png" alt="" width="72" />

# GitHub Wrapped

Your year in code, wrapped. Enter a GitHub username and get a recap. No account needed.

**Start date:** December 25, 2026 · **End date:** TBD

</div>

## Preview

Coming once the website is ready.

## Why I made this

It started with Spotify Wrapped. By 2026 everyone had one: Pinterest, YouTube, even Uber Eats. (March was a rough month. I was having a lot of Chinese takeout.)

I wanted one for my code. 2026 was the first year I took coding seriously: my first internship, a bunch of hackathons, and projects that real people actually used, like [tokenholic](https://github.com/ansonnchan/tokenholic) and [Pear Programming](https://github.com/ansonnchan/Pear-Programming) (yes, this is a shameless plug). I'm proud of it, and I wanted a proper way to look back on it.

I couldn't find an official one from GitHub, so I'm making my own.

## What you get

- **Your numbers:** commits, pull requests, issues and reviews, compared with the previous year or month
- **Your habits:** contribution graph, longest streak, busiest days, top repo and languages
- **Fun comparisons:** "If every contribution were a page, you'd have read *The Great Gatsby* 11 times."
- **Coming later:** a coding personality, a sarcastic roast, a share card and how you rank against other developers

## Tech stack

- **API:** Python and FastAPI, using GitHub's GraphQL API
- **Planned:** Next.js and TypeScript for the website, DynamoDB for caching, AWS Lambda and Vercel for hosting, Terraform for setup

## How to use

The website isn't live yet, but you can run the API. You need [uv](https://docs.astral.sh/uv/) and a classic GitHub token with no scopes. Copy `.env.example` to `.env`, add your token, then run:

```bash
cd api
uv run --env-file ../.env python local.py
```

Open <http://localhost:8000/docs> and try a username. The cache runs in memory, so you don't need an AWS account.

## Docs

- [Design](docs/design.md): what it does and the product rules
- [Architecture](docs/architecture.md): how it works, caching and privacy

---

Not affiliated with, endorsed by or sponsored by GitHub. Please don't sue me, Microsoft 💔
