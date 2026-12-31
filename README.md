<div align="center">

<img src="web/public/mascot/mascot-main.png" alt="" width="72" />

# Git Wrapped

spotify wrapped, but for github

<a href="https://my-git-wrapped.vercel.app"><img src="docs/preview.gif" alt="A recording of Git Wrapped: typing a username, a snowplough flattening the snowman while it loads, then story cards with the year's contributions, top languages, ranking and coding personality" width="720" /></a>

</div>

> Not affiliated with GitHub or Microsoft. Please don't sue me 💔

## What is Git Wrapped?

Git Wrapped is a project inspired by Spotify Wrapped that turns your GitHub activity into a personal year in review. It uses your public activity, though you can sign in with GitHub to include your private activity for a more complete recap.

## Why I built it

For me, 2026 is a year I'll remember for a long time. It was the first year I took programming seriously. I attended my first hackathon, built projects that had actual users, and even experienced my first two software engineering internships.

I'm incredibly proud of how far I've come, and wanted something to commemorate it. Somewhere along the way, all those little commits, late nights, bugs and breakthroughs had added up to something worth looking back on.

## Author's note

Yes, this is a project that started just for me. But while I was building it, I thought it could be nice for other people like me who, towards the end of a year, feel quite nostalgic and sentimental.

So more than anything, I hope this gives you a moment to pause and appreciate your own year.

Maybe it was your first commit. Maybe it was the project you almost gave up on. Maybe it was a year of learning, starting over, or simply showing up even when you didn't feel like it.

Whatever your year looked like, I hope you can look back on it with a little pride.

Here's to everything you've built, broken and learnt, and everything still waiting to be.

— Anson Chan, creator of Git Wrapped, December 31, 2026

> P.S. The music player plays [Harryan Yoonsoan's cover](https://www.youtube.com/watch?v=xd7IV8TcDZM) of "Snowman", [originally by Sia](https://www.youtube.com/watch?v=gset79KMmt0) and written by Sia and Greg Kurstin. A little easter egg: I had this on repeat the entire week I spent coding Git Wrapped.

## How it works

```mermaid
flowchart LR
    you([You]) --> web[Next.js] --> api[FastAPI]
    api <--> redis[(Redis)]
    api --> github[GitHub GraphQL API]
    find[50,001 developers] --> sqs[SQS] --> lambda[Lambda] --> s3[(S3)]
    s3 -- rankings --> api
```

- **Rankings:** GitHub doesn't publish how developers compare, so I checked 485,650 random account numbers and collected a year of activity for 49,996 people. An AWS pipeline (SQS, Lambda and S3, set up with Terraform) did it in 5 hours with no failed batches, using about 1% of Lambda's free allowance. [How I did it](docs/benchmarking.md)
- **Recaps:** each one is built from GitHub's GraphQL API and saved in Redis. If many people open the same new recap at once, GitHub is only asked once. New recaps pause before GitHub's hourly limit runs out, while saved ones keep working. [Architecture](docs/architecture.md)
- **Personalities:** your year is matched to one of twelve, such as Streak Goblin or Hibernator, using simple rules instead of AI.
- **Private activity:** anything you add by signing in is never saved.

## Tech stack

| Part | Built with |
| --- | --- |
| Website | Next.js, TypeScript |
| API | Python, FastAPI, GitHub's GraphQL API |
| Cache | Redis |
| Benchmark | AWS Lambda, SQS, S3, Terraform |
| Hosting | Vercel, Upstash |
| Tests | pytest, Node's test runner, GitHub Actions |

## Run it yourself

You need [uv](https://docs.astral.sh/uv/), [Node.js](https://nodejs.org) 24 or newer and a classic GitHub token with no scopes. Copy `.env.example` to `.env` and add your token, then start the API:

```bash
cd api && uv run --env-file ../.env python local.py
```

In a second terminal, start the website:

```bash
cd web && npm install && npm run dev
```

Open <http://localhost:3000>. The cache runs in memory, so you don't need a database. Signing in is optional and has [its own setup](docs/deploy.md#sign-in-on-your-own-computer).

<sub>The code is under the [MIT licence](LICENSE). Language logos are from [Devicon](https://devicon.dev), also MIT. The song and its cover art belong to their owners and aren't covered.</sub>
