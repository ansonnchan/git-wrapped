# Design

What GitHub Wrapped does and the product rules behind it. See [architecture](architecture.md) for how it works.

## Recap

A recap includes:

1. **Totals:** commits, pull requests, issues, reviews, repositories with commits, and repositories created (including how many are still empty)
2. **Patterns:** contribution graph, longest streak, active days, busiest days, most active weekday and month, daily averages, top repo and top languages
3. **Activity:** pull requests merged or closed, reviews given and repos starred
4. **Change:** each number compared with the previous period
5. **Fun comparisons:** such as "If every contribution were a page, you'd have read *The Great Gatsby* 11 times", chosen to suit the size of the number
6. **Personality and roast**
7. **Share card**
8. **Benchmark (phase 2):** how the numbers rank against a sample of active developers, such as "47 pull requests, more than 92% of active developers"

## Periods

- **Calendar year** is the main view, such as "2026 Wrapped". An unfinished year shows as "2027 so far". During January the site opens on last year, since the new one is nearly empty.
- **Calendar month** is the second view and gives people a reason to come back.
- **Year picker:** choose any year since the user joined GitHub, or earlier if they have older commits. An empty year shows a playful message and a link to the nearest active year.
- **Empty years:** hidden private work also looks empty, so say "No public contributions found" and keep the joke gentle, such as "Your GitHub was feeling a little shy." From phase 1B, invite the user to sign in to include private work. Only a signed-in user gets the harsher lines, such as "A remarkably productive year of doing absolutely nothing."
- Rankings start with 2026. Earlier years show the full recap without them, since ranking them would mean crawling those years for the whole sample.
- An unfinished period is compared with the same number of days in the previous one.
- Periods start and end in UTC.

Everything works anonymously. GitHub sign-in is optional and only adds private contributions to the counts and calendar.

## Personalities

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
