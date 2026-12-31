# Benchmarking

How Git Wrapped can say "you beat 90% of active developers". GitHub doesn't publish those numbers, so we collected our own from 50,000 random people.

## The pipeline

```text
1. FIND (own computer)

random account numbers --> GitHub GraphQL --> 50,001 people with activity in 2026 (SQLite)

2. COLLECT (AWS)

SQLite --> SQS FIFO queue --> Lambda, one at a time --> GitHub GraphQL
               |                        |
               | failed twice           v
               v                 S3, one file per batch
        dead-letter queue

3. RANK (own computer)

S3 --> SQLite --> percentiles --> rankings.json in the repo --> the live API
```

AWS is only used for step 2 and can be deleted afterwards. The website reads one small file, so rankings cost nothing to keep.

## 1. Find 50,000 random people

GitHub has no "random user" button. Picking people from popular repos or search would favour unusually active ones and make everyone else look worse.

Instead, [`find.py`](../api/benchmark/find.py) uses the fact that GitHub numbers its accounts in order:

1. Look up the newest account to get the highest number.
2. Pick random numbers below it, and turn each into the ID that GraphQL expects. No usernames are needed.
3. Check 50 at a time, and keep the people with at least one contribution in 2026, not counting joining GitHub.

Every number checked is saved, so nobody is picked twice and the search can stop and carry on at any time.

| Checked | Accounts |
| --- | --- |
| People | 333,876 |
| Missing or deleted | 125,466 |
| Organizations | 13,108 |
| Placeholders from imported projects ("mannequins") | 9,406 |
| Bots | 3,794 |
| **Total** | **485,650** |

**50,001 of the 333,876 people (15%) were active in 2026.** Half of those had 7 contributions or fewer.

## 2. Collect a year of data for each

[`pipeline.py`](../api/benchmark/pipeline.py) puts everyone in an SQS queue, 20 people per message, so about 2,500 messages. Each one starts a Lambda function, [`collect.py`](../api/benchmark/collect.py), which asks GitHub for daily contributions, commits, pull requests, issues, reviews and the private count, then saves them to S3.

| Part | Why |
| --- | --- |
| **SQS** | The crawl takes hours, but one Lambda run lasts 15 minutes at most. A queue splits the work up and remembers what is left |
| **FIFO, one message group** | Only one batch runs at a time. GitHub's limit is the bottleneck, so more workers would only get blocked sooner |
| **Dead-letter queue** | A batch that fails twice is set aside to look at, instead of being lost or tried forever |
| **Lambda** | No server to run, and the crawl goes on with the computer closed |
| **S3, one file per batch** | A repeated batch overwrites its own file, so retries never count anyone twice |
| **Terraform** | The whole setup is in [`infra/crawl`](../infra/crawl/main.tf), so it can be created, and deleted afterwards, without clicking around in AWS |

### Staying within GitHub's limits

The crawler shares its 5,000 points an hour with the live site.

- **Points were not the real limit.** 20 people cost only 1 point, but back-to-back requests were blocked after about 30 seconds. Resting for as long as each request took avoided that.
- **Visitors come first.** The crawler waits when only half of the hourly points are left.
- **Refusals:** wait as long as GitHub says, at least a minute, and twice as long each time. Stop after 5 in a row, since GitHub can ban tokens that keep asking.

### Handling failures

- **Batch size:** 20 worked in early tests, while 30 or more often failed.
- **Too heavy:** very busy people can make a request time out. The batch is split in half, again and again, until the problem is down to one person.
- **Still failing:** that person is recorded as failed. Busy people fail most, so losing them quietly would make rankings look better than they are.
- **Same end date:** the last day is sent with every message, because the crawl can run past midnight.

### Keeping it free

- At most two tries of 5 minutes for 2,500 batches, with 256 MB of memory, is 375,000 GB-seconds. Lambda's free allowance is 400,000 a month, so even the worst case fits.
- As a backup, a budget blocks the crawler's permissions at $1. Cost numbers can arrive hours late, so the real protection is the limit above.
- The crawler's role can only read its queue, write to its bucket and write logs.

## 3. Turn it into rankings

[`percentiles.py`](../api/benchmark/percentiles.py) goes through the year day by day. For each day, it works out what it takes to beat 50% to 99% of active people in contributions, active days and longest streak. Pull requests only have a yearly total, so they are for whole years.

- **Fair in the middle of a year:** someone's recap on March 10 is compared with where people were on March 10, not with a full year.
- **"Active" means one contribution a month so far.** Without this, a handful of contributions would beat half of everyone.
- **Ties don't count as beating,** and numbers are rounded so that "more than 80%" is never really 79.9%.
- **Public against public:** private work never affects a ranking, because we only have public numbers for everyone else.

The result is `api/app/rankings.json`, which the API reads directly.

## Privacy

Only account numbers and counts are kept, never usernames. The raw data stays out of the repo.

## Limits of the data

- It is a sample. 50,000 people gives a margin of error of about 0.4 points around the middle. Rankings only compare those who count as active, a smaller group, so their margin is wider.
- People who failed to collect are left out, and they are often the busiest.
- It is a snapshot of 2026. Later years are compared with it until someone runs it again.

## Results

Collected on December 30, 2026, for January 1 to December 30.

| | |
| --- | --- |
| People collected | 49,996 of 50,001 |
| Deleted since we found them | 5 |
| Failed | 0 |
| Daily counts | 18.2 million |
| Batches | 2,501, none failed |
| Time | 5 hours |
| Lambda use | About 4,500 GB-seconds, 1% of the free allowance |
| Count as active | 20,632 |

What it took in 2026 to be in the top part of those active people:

| | Top 50% | Top 20% | Top 10% | Top 1% |
| --- | --- | --- | --- | --- |
| Contributions | 48 | 226 | 686 | 6,480 |
| Active days | 12 | 44 | 101 | 281 |
| Longest streak | 4 | 7 | 13 | 74 |
| Pull requests | 1 | 4 | 13 | 183 |

With 20,632 people, the margin of error is about 0.7 points around the middle.
