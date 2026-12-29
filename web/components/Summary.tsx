import Link from 'next/link';
import { useEffect, useRef, type ReactNode } from 'react';
import type { Ranked, Recap } from '../lib/api';
import * as words from '../lib/words';
import { otherYear, yearName } from '../lib/dates';
import { Account } from './Account';
import { Graph } from './Graph';
import { HomeLink } from './HomeLink';
import { ReplayIcon } from './ReplayIcon';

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
export function Summary({ recap, invite, onReplay }: { recap: Recap; invite: boolean; onReplay: () => void }) {
  const { user, totals, busiest_days: busiest, top_weekday: weekday, top_month: month, top_repo: repo, languages } = recap;
  const title = useRef<HTMLHeadingElement>(null);
  // the story's buttons are gone, so keyboard and screen reader users start from here
  useEffect(() => title.current?.focus(), []);

  const today = new Date();
  const other = otherYear(words.yearOf(recap), user.years, today);
  const personality = words.personalityWords(recap);
  const tied = busiest && busiest.dates.length > 1 ? busiest.dates.length : 0;
  const repoName = repo ? words.repoName(repo.name, user.login) : '';
  const rest = 100 - languages.reduce((sum, { percent }) => sum + percent, 0);
  const shares = languages.map(({ name, color, percent }) => ({ name, color: color ?? GREY, percent }));
  if (rest >= 0.5) shares.push({ name: 'Other', color: GREY, percent: rest });

  const rank = (name: Ranked) => {
    const top = words.topPercent(recap.rankings[name]);
    return top && <small className="rank">{top}</small>;
  };

  return (
    <section className="sum" aria-label="Summary">
      <div>
        <div className="head">
          <img src="/mascot/mascot-happy.webp" alt="" />
          <div>
            <h1 ref={title} tabIndex={-1}>@{user.login}, {words.yearLabel(recap)}</h1>
            <small>
              {personality && <>{personality.title} · </>}
              Updated {words.ago(recap.updated_at, today)}
              {other && <> · <Link href={`/u/${user.login}/${other}`} prefetch={false}>See {yearName(other, today)}</Link></>}
            </small>
          </div>
          <div className="tools">
            <button className="icon" aria-label="Replay" title="Replay" onClick={onReplay}>
              <ReplayIcon />
            </button>
            <HomeLink />
          </div>
        </div>
        <div className="grid">
          <div className="hero wide">
            <span className="num">{words.number(totals.contributions)}</span>
            {totals.contributions === 1 ? 'contribution' : 'contributions'}
            {rank('contributions')}
            <small>{words.changeLine(recap)}</small>
          </div>
          <Card title="Commits" className="half"><span className="num">{words.number(totals.commits)}</span></Card>
          <Card title="Pull requests" className="half"><div className="score"><span className="num">{words.number(totals.pull_requests)}</span>{rank('pull_requests')}</div></Card>
          <div className="full"><Graph recap={recap} /></div>
          <Card title="Active days" note={`of ${recap.days.length}`}><div className="score"><span className="num">{recap.active_days}</span>{rank('active_days')}</div></Card>
          <Card title="Longest streak"><div className="score"><span className="num">{words.count(recap.longest_streak, 'day')}</span>{rank('longest_streak')}</div></Card>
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
            <Card title={recap.includes_private ? 'Top public repo' : 'Favourite repo'} note={words.count(repo.commits, 'commit')} className={languages.length ? 'line' : 'line rest'}>
              <span className={repoName.length > 20 ? 'num many' : 'num'}>{repoName}</span>
            </Card>
          )}
          {languages.length > 0 && (
            <Card title={recap.includes_private ? 'Public languages' : 'Languages'} className="wide">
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
        <Account recap={recap} invite={invite} />
        <small className="legal">{Object.keys(recap.rankings).length > 0 && `Ranked against active developers${recap.includes_private ? ' by public work' : ''}. `}An independent project, not affiliated with GitHub or Git</small>
      </div>
    </section>
  );
}
