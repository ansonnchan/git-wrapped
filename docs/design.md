# Design

What Git Wrapped does and the product rules behind it. See [architecture](architecture.md) for how it works.

## Recap

A recap includes:

1. **Totals:** commits, pull requests, issues, reviews, repositories with commits, and repositories created (including how many are still empty)
2. **Patterns:** contribution graph, longest streak, active days, busiest days, most active weekday and month, daily averages, top repo and top languages
3. **Change:** contributions, commits, pull requests, issues and reviews compared with the previous year
4. **Fun comparisons:** such as "If every contribution were a page, you'd have read *The Great Gatsby* 11 times", chosen to suit the size of the number. Each replay shows the next one.
5. **Personality and roast**
6. **Share card**
7. **Benchmark (phase 2):** how the numbers rank against a sample of active developers, such as "47 pull requests, more than 92% of active developers"

The website does not show merged pull requests or starred repos, so it does not load `/activity`. The API still offers it.

## Website

- **Story:** a phone-shaped card over a painted winter cabin scene moves through nine slides in about 40 seconds. Visitors can pause, go back and forth, or skip.
- **Summary:** the main numbers on one screen, with a Replay button. It says when the recap was last updated.
- **Busiest day:** list every day tied for the most contributions.
- **Loading:** on wide screens a tractor flattens the mascot's snowman. Every load is held for at least 2.4 seconds so it can be seen. Phones and visitors who prefer reduced motion never wait for it.
- **Jokes:** show one only when the numbers make it true, with a neutral line otherwise.
- **Top bar:** music, Home, About and the GitHub repository, on every page. Home is left out where the page has its own: the home page, the story and the summary.
- **Music:** one song on repeat, from a small player behind the record at the top left. It opens by itself on wide screens. Browsers may block the sound until the first click, so it tries again then. A click anywhere else closes the player, and the song goes on.
- **One look:** the scene is always at dusk, so there is no light or dark mode.
- **Personality card:** the last card of the story. Its picture is inside the card, above the title, instead of the mascot beside it. Personalities without a picture yet use the deadpan mascot. The summary shows the name under the username.

## Periods

- **Calendar year** is the main view, such as "2026 Wrapped". A new year opens on December 1, shown as "2027 so far" until it ends. Until then the site shows the year before.
- **Yearly only:** the website shows years. The API also supports calendar months, but the website does not use them.
- **Two years at most:** there is no year picker. The summary has a small link to the year before. The website starts at 2025, so older addresses open the latest year instead.
- **Empty years:** hidden private work also looks empty, so say "No public contributions found" and keep the joke gentle, such as "Your GitHub was feeling a little shy." From phase 1B, invite the user to sign in to include private work. Only a signed-in user gets the harsher lines, such as "A remarkably productive year of doing absolutely nothing."
- Rankings start with 2026. Earlier years show the full recap without them, since ranking them would mean crawling those years for the whole sample.
- An unfinished period is compared with the same number of days in the previous one.
- Periods start and end in UTC.

Everything works anonymously. GitHub sign-in is optional and only adds private contributions to the counts and calendar.

## Personalities

Code assigns the personality and the AI only writes the roast, so results stay consistent. Only years have one. The cutoffs are judgement calls, checked on five real accounts:

| Personality | Yearly rule |
| --- | --- |
| One-Hit Wonder | 25%+ of contributions on one day, with no tie |
| Weekend Warrior | 40%+ of contributions on weekends (an even spread gives 29%) |
| The Enigma | Known private work is 50%+ of contributions |
| Backseat Driver | 25+ reviews, and more reviews than pull requests |
| Streak Goblin | 21+ day streak |
| Good Samaritan | 10+ pull requests outside their own account, across 3+ owners |
| Serial Starter | 10+ repos created |
| Hibernator | 60+ quiet days between two active ones |
| The Repo Butterfly | Commits in 12+ repos |
| One-Repo Monogamist | 90%+ of public commits in one repo |
| Ghost | 1 to 11 contributions |
| Wildcard | Nothing else matches |

- Check Ghost first, then rank the others by how far each passes its cutoff (value divided by cutoff). Stop at twice the cutoff, or big counts would always beat percentages. Ties go to the one listed first.
- The percentage rules and Hibernator need at least 25 contributions, or 25 public commits for One-Repo Monogamist.
- An unfinished year uses the same cutoffs with the numbers so far, so its personality can still change.
- An empty year has no personality.

Once the benchmark exists, replace guesses with percentiles where possible, such as "top 5% for weekend share".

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
