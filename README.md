<div align="center">

<img src="web/public/mascot/mascot-main.png" alt="" width="72" />

# Git Wrapped

Your year in code, wrapped. Enter a GitHub username and get a recap. No account needed.

**[my-git-wrapped.vercel.app](https://my-git-wrapped.vercel.app)**

**Start date:** December 25, 2026 · **End date:** TBD

</div>

## Preview

![The home page: a mascot in a Santa hat and a snowman in front of a snowy cabin](docs/preview.jpg)

## Why I made this

It started with Spotify Wrapped. By 2026 everyone had one: Pinterest, YouTube, even Uber Eats. (March was a rough month. I was having a lot of Chinese takeout.)

I wanted one for my code. 2026 was the first year I took coding seriously: my first internship, a bunch of hackathons, and projects that real people actually used, like [tokenholic](https://github.com/ansonnchan/tokenholic) and [Pear Programming](https://github.com/ansonnchan/Pear-Programming) (yes, this is a shameless plug). I'm proud of it, and I wanted a proper way to look back on it.

I couldn't find an official one from GitHub, so I'm making my own.

## What you get

- **Your numbers:** commits, pull requests, issues and reviews, compared with the previous year
- **Your habits:** contribution graph, longest streak, busiest days, top repo and languages
- **Fun comparisons:** "If every contribution were a page, you'd have read *The Great Gatsby* 11 times."
- **Your coding personality:** one of twelve, such as Streak Goblin or Hibernator
- **Private work, if you like:** sign in with GitHub to count it. It is never saved, and private repo names never show
- **Your rank:** how your 2026 compares with a random sample of active developers

## Tech stack

- **Website:** Next.js, TypeScript and plain CSS
- **API:** Python and FastAPI, using GitHub's GraphQL API, with Redis for caching
- **Benchmark:** a one-off crawl on AWS Lambda, SQS and S3
- **Hosting:** Vercel for the website and API, Upstash for Redis

## How to use

Open [my-git-wrapped.vercel.app](https://my-git-wrapped.vercel.app) and enter a username.

To run it on your computer, you need [uv](https://docs.astral.sh/uv/), [Node.js](https://nodejs.org) 24 or newer and a classic GitHub token with no scopes. Copy `.env.example` to `.env`, add your token, then start the API:

```bash
cd api
uv run --env-file ../.env python local.py
```

In a second terminal, start the website:

```bash
cd web
npm install
npm run dev
```

Open <http://localhost:3000> and enter a username. The cache runs in memory, so you don't need a database.

Signing in is optional. To turn it on, [register an OAuth app](https://github.com/settings/applications/new) with `http://localhost:3000/auth/callback` as its redirect URI, copy `web/.env.example` to `web/.env.local` and fill in the last three values.

## Credits

The language logos are from [Devicon](https://devicon.dev) (MIT licence).

## Docs

- [Design](docs/design.md): what it does and the product rules
- [Architecture](docs/architecture.md): how it works, caching and privacy
- [Benchmarking](docs/benchmarking.md): how 50,000 random developers were collected for the rankings
- [Deploy](docs/deploy.md): putting it online

---

Not affiliated with, endorsed by or sponsored by GitHub. Please don't sue me, Microsoft 💔
