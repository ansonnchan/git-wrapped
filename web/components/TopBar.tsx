'use client';

import { usePathname } from 'next/navigation';
import { HomeLink } from './HomeLink';

/** Home, about and the code, on every page. */
export function TopBar() {
  const home = usePathname() === '/';
  return (
    <header className="bar">
      {!home && <HomeLink />}
      <button className="icon" popoverTarget="about" aria-label="About" title="About">
        <svg className="line-icon" viewBox="0 0 20 20" aria-hidden="true"><path d="M10 2.5a7.5 7.5 0 1 0 0 15 7.5 7.5 0 0 0 0-15M10 9.2v4.3M10 6.4v.1" /></svg>
      </button>
      <a className="icon" href="https://github.com/ansonnchan/github-wrapped" target="_blank" rel="noreferrer" aria-label="Code on GitHub" title="Code on GitHub">
        <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 0c4.42 0 8 3.58 8 8a8.013 8.013 0 0 1-5.45 7.59c-.4.08-.55-.17-.55-.38 0-.27.01-1.13.01-2.2 0-.75-.25-1.23-.54-1.48 1.78-.2 3.65-.88 3.65-3.95 0-.88-.31-1.59-.82-2.15.08-.2.36-1.02-.08-2.12 0 0-.67-.22-2.2.82-.64-.18-1.32-.27-2-.27-.68 0-1.36.09-2 .27-1.53-1.03-2.2-.82-2.2-.82-.44 1.1-.16 1.92-.08 2.12-.51.56-.82 1.28-.82 2.15 0 3.06 1.86 3.75 3.64 3.95-.23.2-.44.55-.51 1.07-.46.21-1.61.55-2.33-.66-.15-.24-.6-.83-1.23-.82-.67.01-.27.38.01.53.34.19.73.9.82 1.13.16.45.68 1.31 2.69.94 0 .67.01 1.3.01 1.49 0 .21-.15.45-.55.38A7.995 7.995 0 0 1 0 8c0-4.42 3.58-8 8-8Z" /></svg>
      </a>
      <div id="about" className="about" popover="auto" role="dialog" aria-label="About Git Wrapped">
        <p>Git Wrapped was inspired by Spotify Wrapped, and the idea that GitHub deserves its own little year in review.</p>
        <p>
          2026 was a year of firsts for me: my first hackathon, projects that reached real users, and two software engineering
          internships. It was the year I started taking programming seriously, and I wanted a proper way to look back on it.
        </p>
        <p>
          More than anything, I hope it reminds you that all those little commits, late nights and small steps add up. Sometimes you
          don’t realise how far you’ve come until you stop and look back.
        </p>
        <p>— Anson, December 25, 2026</p>
        <small>Made from public GitHub activity. An independent project, not affiliated with GitHub or Microsoft.</small>
      </div>
    </header>
  );
}
