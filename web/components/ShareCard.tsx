import type { CSSProperties } from 'react';
import type { Recap } from '../lib/api';
import * as words from '../lib/words';

export const SHAPES = {
  tall: { width: 1080, height: 1920 }, // instagram and whatsapp stories
  wide: { width: 1200, height: 630 }, // link previews
};
export type Shape = keyof typeof SHAPES;

const LINE = '2px solid #f8ecd82b';
const NO_LINE = '0px solid #0000'; // leaving a border undefined breaks the drawing
const title: CSSProperties = { fontFamily: 'Young Serif', lineHeight: 1.1 };

/** The biggest size, up to a limit, that keeps the text on one line. */
const fit = (text: string, width: number, biggest: number) => Math.min(biggest, Math.floor(width / (text.length * 0.64)));

/** The picture people share. Only flexbox and inline styles work here, because it is drawn without a browser. */
export function ShareCard({ recap, shape, scene, mascot }: { recap: Recap; shape: Shape; scene: string; mascot: string }) {
  const { user, totals, top_repo: repo } = recap;
  const tall = shape === 'tall';
  const inside = tall ? 816 : 600; // width of the text
  const name = words.personalityWords(recap)?.title ?? '';
  const repoName = repo && words.repoName(repo.name, user.login);
  const who = `@${user.login}, ${words.yearLabel(recap)}`;
  const stats = [
    [words.number(totals.contributions), totals.contributions === 1 ? 'contribution' : 'contributions'],
    [words.number(recap.active_days), recap.active_days === 1 ? 'active day' : 'active days'],
    [words.count(recap.longest_streak, 'day'), 'longest streak'],
  ];

  const header = (
    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', width: '100%', padding: '0 8px' }}>
      <span style={{ fontSize: fit(who, tall ? 720 : 900, tall ? 36 : 27) }}>{who}</span>
      <span style={{ ...title, fontSize: tall ? 44 : 31 }}>Git Wrapped</span>
    </div>
  );
  const picture = <img src={mascot} width={tall ? 594 : 430} height={tall ? 520 : 376} alt="" />;
  const text = (
    <div
      style={{
        display: 'flex', flexDirection: 'column', width: inside, flex: tall ? 1 : 'none',
        justifyContent: 'space-between', alignItems: tall ? 'center' : 'flex-start', gap: 16,
      }}
    >
      {!tall && <span style={{ fontSize: 24, opacity: 0.8 }}>My coding personality</span>}
      <span style={{ ...title, fontSize: fit(name, inside, tall ? 124 : 92), whiteSpace: 'nowrap' }}>{name}</span>
      <div
        style={{
          display: 'flex', justifyContent: tall ? 'center' : 'flex-start', maxWidth: tall ? 760 : 560,
          fontSize: tall ? 40 : 28, lineHeight: 1.35, textAlign: tall ? 'center' : 'left', textWrap: 'balance', opacity: 0.94,
        }}
      >
        {words.shareLine(recap)}
      </div>
      <div style={{ display: 'flex', width: tall ? '100%' : 'auto' }}>
        {stats.map(([value, label], i) => (
          <div
            key={label}
            style={{
              display: 'flex', flexDirection: 'column', alignItems: tall ? 'center' : 'flex-start', width: tall ? '33.33%' : 'auto',
              padding: tall ? '0px' : `0 26px 0 ${i ? 26 : 0}px`, borderLeft: i ? LINE : NO_LINE,
            }}
          >
            <span style={{ ...title, fontSize: fit(value, tall ? 250 : 200, tall ? 58 : 44), color: i ? '#f8ecd8' : '#ffc67d' }}>{value}</span>
            <span style={{ fontSize: tall ? 29 : 21 }}>{label}</span>
          </div>
        ))}
      </div>
      {repoName && (
        <div
          style={{
            display: 'flex', flexDirection: tall ? 'column' : 'row', alignItems: tall ? 'center' : 'baseline', width: '100%',
            gap: tall ? 0 : 12, paddingTop: tall ? 26 : 0, borderTop: tall ? LINE : NO_LINE,
          }}
        >
          <span style={{ fontSize: tall ? 29 : 23, whiteSpace: 'nowrap' }}>Favourite repo</span>
          <span
            style={{
              ...title, display: 'block', maxWidth: tall ? inside : 420, lineClamp: 1,
              fontSize: Math.max(fit(repoName, tall ? inside : 420, tall ? 54 : 31), tall ? 28 : 20),
            }}
          >
            {repoName}
          </span>
        </div>
      )}
    </div>
  );

  return (
    <div style={{ display: 'flex', width: '100%', height: '100%', color: '#f8ecd8', fontFamily: 'Instrument Sans' }}>
      <img src={scene} {...SHAPES[shape]} style={{ position: 'absolute' }} alt="" />
      <div
        style={{
          display: 'flex', flexDirection: 'column', width: '100%', gap: tall ? 26 : 12,
          padding: tall ? '208px 80px 340px' : '34px 40px 22px',
        }}
      >
        {tall && header}
        <div
          style={{
            display: 'flex', flex: 1, flexDirection: tall ? 'column' : 'row', alignItems: 'center',
            gap: tall ? 26 : 22, padding: tall ? '48px 50px' : '0 24px',
            border: '2px solid #f8ecd838', borderRadius: tall ? 44 : 32, background: '#1a293de0',
          }}
        >
          {tall && <span style={{ fontSize: 36, opacity: 0.8 }}>My coding personality</span>}
          {picture}
          {text}
        </div>
        {!tall && header}
      </div>
    </div>
  );
}
