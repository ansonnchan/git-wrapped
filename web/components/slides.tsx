import type { CSSProperties, ReactNode } from 'react';
import type { Personality as PersonalityName, Recap } from '../lib/api';
import { logoFor } from '../lib/logos';
import * as words from '../lib/words';
import { CountUp } from './CountUp';
import { Graph } from './Graph';
import type { Mood } from './Mascot';

type Pose = Mood | 'sitting' | 'peeking' | 'mug' | 'party' | 'arms' | 'gopher' | PersonalityName;

export const picture = (pose: Pose) => `/mascot/mascot-${pose}.webp`;

export type Slide = {
  name: string;
  seconds: number;
  pose: Pose;
  place: 'left' | 'right' | 'peek' | 'lean' | 'inside'; // where the mascot is around the card, or in it
  body: ReactNode;
};

const MONTHS = [
  'January', 'February', 'March', 'April', 'May', 'June',
  'July', 'August', 'September', 'October', 'November', 'December',
];

// the type for css variables in a style
const vars = (values: Record<`--${string}`, string | number>) => values as CSSProperties;

const Title = ({ children }: { children: ReactNode }) => <p className="title">{children}</p>;

/** One big name, shrunk to stay on one line. */
const Word = ({ children }: { children: string }) => (
  <div className="big word" style={vars({ '--len': children.length })}>{children}</div>
);

function Totals({ recap }: { recap: Recap }) {
  const { contributions } = recap.totals;
  const badge = words.changeBadge(contributions, recap.previous_totals.contributions);
  const joke = words.lastYearJoke(recap);
  return (
    <>
      <Title>Your {words.yearLabel(recap)}</Title>
      <div className="big gold"><CountUp to={contributions} /></div>
      <h2>{contributions === 1 ? 'contribution' : 'contributions'}</h2>
      {badge && <div className="badge">{badge}</div>}
      <p>{words.lastYearLine(recap)}{joke && <><br />{joke}</>}</p>
    </>
  );
}

function MadeOf({ recap: { totals, previous_totals: before }, recap }: { recap: Recap }) {
  const tiles = [
    ['commit', totals.commits, before.commits],
    ['pull request', totals.pull_requests, before.pull_requests],
    ['issue', totals.issues, before.issues],
    ['review', totals.reviews, before.reviews],
  ] as const;
  const line = words.madeOfLine(recap);
  return (
    <>
      <Title>What it was made of</Title>
      <div className="tiles">
        {tiles.map(([thing, now, then]) => (
          <div key={thing}>
            <span className="num"><CountUp to={now} /></span>
            {now === 1 ? thing : `${thing}s`}
            <small>{words.changeFrom(now, then, words.yearOf(recap) - 1)}</small>
          </div>
        ))}
      </div>
      {line && <p>{line}</p>}
    </>
  );
}

function ActiveDays({ recap }: { recap: Recap }) {
  return (
    <>
      <Title>Days you showed up</Title>
      <Word>{words.count(recap.active_days, 'day')}</Word>
      <p>Out of {recap.days.length}{recap.finished ? '' : ' so far'}.</p>
      <Graph recap={recap} />
      <p>{words.streakLine(recap)}</p>
    </>
  );
}

function BusiestDays({ recap: { busiest_days: busiest, top_weekday: weekday } }: { recap: Recap }) {
  if (!busiest || !weekday) return null;
  const { dates } = busiest;
  const contributions = words.count(busiest.count, 'contribution');
  return (
    <>
      {dates.length === 1 ? (
        <>
          <Title>Your biggest day</Title>
          <Word>{words.dayName(dates[0], 'long')}</Word>
          <p>{contributions} in one day</p>
        </>
      ) : (
        <>
          <Title>Your biggest days, a {dates.length}-way tie</Title>
          <ul className="ties" style={vars({ '--rows': Math.ceil(dates.length / 2) })}>
            {dates.map((date) => <li key={date}>{words.dayName(date, 'short')}</li>)}
          </ul>
          <p>{contributions} each</p>
        </>
      )}
      <hr />
      <Title>Your usual busiest day</Title>
      <h2>{weekday.name}</h2>
      <p>{words.weekdayLine(weekday)}</p>
    </>
  );
}

function BestMonth({ recap: { top_month: top, month_averages: averages } }: { recap: Recap }) {
  if (!top) return null;
  const list = Object.entries(averages).map(([month, average]) => `${month} ${average}`).join(', ');
  const tree = (kind: string) => <img src={`/scene/${kind}.webp`} alt="" />;
  return (
    <>
      <Title>Your best month</Title>
      <Word>{top.name}</Word>
      <div className="months" role="img" aria-label={`Average contributions a day by month: ${list}`}>
        {MONTHS.map((month, i) => {
          const best = month === top.name;
          const height = best ? 1 : (averages[month] ?? 0) / (top.average || 1);
          return (
            <div key={month} className={best ? 'best' : ''}>
              {height > 0 && (
                <i style={vars({ '--v': height, '--delay': `${0.25 + i * 0.05}s` })}>
                  {tree(best || i % 2 ? 'pine-tall' : 'pine')}
                  {best && tree('pine-lit')}
                </i>
              )}
              <b>{month.slice(0, 3)}</b>
            </div>
          );
        })}
      </div>
      <p>{words.perDay(top.average)}, on average</p>
    </>
  );
}

function Repos({ recap }: { recap: Recap }) {
  const { totals, top_repo: top } = recap;
  const created = words.createdLine(recap);
  return (
    <>
      {totals.repos_with_commits > 0 && (
        <h2>You’ve done work in {words.count(totals.repos_with_commits, 'repository', 'repositories')}.</h2>
      )}
      {created && <p>{created}</p>}
      {top && (
        <>
          <hr />
          <Title>Your favourite {recap.includes_private && 'public '}repository is</Title>
          <Word>{words.repoName(top.name, recap.user.login)}</Word>
          <p>{words.count(top.commits, 'commit')}.{totals.repos_with_commits > 1 && ' The others noticed.'}</p>
        </>
      )}
    </>
  );
}

function Languages({ recap: { languages, includes_private: signedIn } }: { recap: Recap }) {
  return (
    <>
      <Title>What you wrote most{signedIn && ' in public'}</Title>
      <Word>{languages[0].name}</Word>
      <div className="langs">
        {languages.map(({ name, color, percent }, i) => {
          const logo = logoFor(name);
          return (
            <div key={name}>
              <i
                style={{
                  width: `${(percent / languages[0].percent) * 100}%`,
                  background: `color-mix(in srgb, ${color ?? '#8b95a1'} 62%, #1b2a3d)`,
                  animationDelay: `${0.3 + i * 0.08}s`,
                }}
              />
              <span>
                <b className={logo ? 'logo' : 'logo dot'} style={logo ? { maskImage: `url(${logo})` } : undefined} />
                {name}
              </span>
              <span>{percent}%</span>
            </div>
          );
        })}
      </div>
    </>
  );
}

function Comparison({ text, note }: { text: string; note: string }) {
  return (
    <>
      <Title>Put another way</Title>
      <h2 className="say">{text}</h2>
      <p>{note}</p>
    </>
  );
}

function Ranking({ percent, thing, than, signedIn }: { percent: number; thing: string; than: string; signedIn: boolean }) {
  return (
    <>
      <Title>How you compare</Title>
      <h2>{thing}</h2>
      <p>{than}</p>
      <div className="big gold"><CountUp to={percent} />%</div>
      <p>of active developers{signedIn && ', counting public work only'}</p>
    </>
  );
}

function Personality({ pose, title, line }: { pose: Pose; title: string; line: string }) {
  return (
    <>
      <Title>Your coding personality</Title>
      <img className="portrait" src={picture(pose)} alt="" />
      <Word>{title}</Word>
      <p>{line}</p>
    </>
  );
}

/** The cards of a recap. A card with nothing to show is left out. */
export function slidesFor(recap: Recap, replay: number): Slide[] {
  const { totals, comparisons, languages } = recap;
  const slides: Slide[] = [
    { name: 'totals', seconds: 4, pose: 'sitting', place: 'left', body: <Totals recap={recap} /> },
    { name: 'made-of', seconds: 4, pose: 'peeking', place: 'lean', body: <MadeOf recap={recap} /> },
    { name: 'active', seconds: 4.5, pose: 'mug', place: 'right', body: <ActiveDays recap={recap} /> },
    { name: 'busiest', seconds: 4.5, pose: 'party', place: 'left', body: <BusiestDays recap={recap} /> },
    { name: 'month', seconds: 4, pose: 'happy', place: 'peek', body: <BestMonth recap={recap} /> },
  ];
  if (totals.repos_with_commits || totals.repos_created) {
    slides.push({ name: 'repos', seconds: 4.5, pose: 'arms', place: 'right', body: <Repos recap={recap} /> });
  }
  if (languages.length) {
    const go = languages[0].name === 'Go';
    slides.push({
      name: 'languages', seconds: 4, pose: go ? 'gopher' : 'large', place: go ? 'lean' : 'peek',
      body: <Languages recap={recap} />,
    });
  }
  if (comparisons.length) {
    slides.push({
      name: 'comparison', seconds: 5, pose: 'puzzled', place: 'right',
      body: <Comparison {...comparisons[replay % comparisons.length]} />,
    });
  }
  const ranking = words.bestRanking(recap);
  if (ranking) {
    slides.push({
      name: 'ranking', seconds: 4.5, pose: 'happy', place: 'left',
      body: <Ranking {...ranking} signedIn={recap.includes_private} />,
    });
  }
  const personality = words.personalityWords(recap);
  if (recap.personality && personality) {
    const pose = recap.personality.name;
    slides.push({
      name: 'personality', seconds: 5, pose, place: 'inside',
      body: <Personality pose={pose} {...personality} />,
    });
  }
  return slides;
}
