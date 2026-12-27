import Link from 'next/link';
import { useEffect, useRef, type ReactNode } from 'react';
import type { Recap } from '../lib/api';
import * as words from '../lib/words';
import { Graph } from './Graph';
import { YearMenu } from './YearMenu';

const GREY = '#8b95a1';
const MAX_DATES = 6; // the story lists every tied day, but the summary has to fit on one screen

type CardProps = { title: string; note?: string; className?: string; children: ReactNode };

const Card = ({ title, note, className, children }: CardProps) => (
  <div className={className}>
    <p className="cap">{title}<small>{note}</small></p>
    {children}
  </div>
);

/** Everything on one screen, over the blurred clearing. */
export function Summary({ recap, onReplay }: { recap: Recap; onReplay: () => void }) {
  const { user, totals, busiest_days: busiest, top_weekday: weekday, top_month: month, top_repo: repo, languages } = recap;
  const title = useRef<HTMLHeadingElement>(null);
  // the story's buttons are gone, so keyboard and screen reader users start from here
  useEffect(() => title.current?.focus(), []);

  const tied = busiest && busiest.dates.length > 1 ? busiest.dates.length : 0;
  const repoName = repo?.name.split('/')[1] ?? '';
  const other = 100 - languages.reduce((sum, { percent }) => sum + percent, 0);
  const shares = languages.map(({ name, color, percent }) => ({ name, color: color ?? GREY, percent }));
  if (other >= 0.5) shares.push({ name: 'Other', color: GREY, percent: other });

  return (
    <section className="sum" aria-label="Summary">
      <div>
        <div className="head">
          <img src="/mascot/mascot-happy.webp" alt="" />
          <div>
            <h1 ref={title} tabIndex={-1}>@{user.login}, {words.yearLabel(recap)}</h1>
            <small>Updated {words.ago(recap.updated_at, new Date())}</small>
          </div>
          <YearMenu name={user.login} year={words.yearOf(recap)} years={user.years} />
        </div>
        <div className="grid">
          <div className="hero wide">
            <span className="num">{words.number(totals.contributions)}</span>
            {totals.contributions === 1 ? 'contribution' : 'contributions'}
            <small>{words.changeLine(recap)}</small>
          </div>
          <Card title="Commits" className="half"><span className="num">{words.number(totals.commits)}</span></Card>
          <Card title="Pull requests" className="half"><span className="num">{words.number(totals.pull_requests)}</span></Card>
          <div className="full"><Graph recap={recap} /></div>
          <Card title="Active days" note={`of ${recap.days.length}`}><span className="num">{recap.active_days}</span></Card>
          <Card title="Longest streak"><span className="num">{words.count(recap.longest_streak, 'day')}</span></Card>
          {busiest && (
            <Card title={tied ? 'Biggest days' : 'Biggest day'} note={`${busiest.count} ${tied ? 'each' : 'that day'}`}>
              <span className={tied && tied <= MAX_DATES ? 'num many' : 'num'}>
                {tied > MAX_DATES ? `${tied} days` : busiest.dates.map((date) => words.dayName(date, 'short').replace(' ', '\u00a0')).join(', ')}
              </span>
            </Card>
          )}
          {weekday && (
            <Card title="Usual busiest day" note={words.perDayShort(weekday.average)} className={repo ? 'half' : 'line'}>
              <span className="num">{weekday.name}</span>
            </Card>
          )}
          {month && (
            <Card title="Best month" note={words.perDayShort(month.average)} className={repo ? 'half' : languages.length ? 'wide' : 'full'}>
              <span className="num">{month.name}</span>
            </Card>
          )}
          {repo && (
            <Card title="Favourite repo" note={words.count(repo.commits, 'commit')} className={languages.length ? 'line' : 'line rest'}>
              <span className={repoName.length > 20 ? 'num many' : 'num'}>{repoName}</span>
            </Card>
          )}
          {languages.length > 0 && (
            <Card title="Languages" className="wide">
              <div className="stack" aria-hidden="true">
                {shares.map(({ name, color, percent }) => <i key={name} style={{ width: `${percent}%`, background: color }} />)}
              </div>
              <div className="key">
                {shares.map(({ name, color, percent }) => (
                  <span key={name}><i style={{ background: color }} />{name} {percent < 1 ? '<1' : Math.round(percent)}%</span>
                ))}
              </div>
            </Card>
          )}
        </div>
        <div className="row">
          <button className="go" onClick={onReplay}>
            <svg viewBox="0 0 20 20" aria-hidden="true"><path d="M4 4v4h4M4.3 8A6.5 6.5 0 1 1 3.5 11" /></svg>Replay
          </button>
          <Link className="go" href="/">
            <svg viewBox="0 0 20 20" aria-hidden="true"><path d="M3 9l7-6 7 6v8H3zM8 17v-5h4v5" /></svg>Home
          </Link>
        </div>
        <small className="legal">An independent project, not affiliated with GitHub or Git</small>
      </div>
    </section>
  );
}
