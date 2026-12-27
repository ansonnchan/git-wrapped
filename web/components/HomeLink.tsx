import Link from 'next/link';

export const HomeLink = () => (
  <Link className="icon" href="/" aria-label="Home" title="Home">
    <svg className="line-icon" viewBox="1 1 18 18" aria-hidden="true"><path d="M3 9l7-6 7 6v8H3zM8 17v-5h4v5" /></svg>
  </Link>
);
