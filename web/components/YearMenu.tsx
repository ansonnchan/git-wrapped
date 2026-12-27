'use client';

import { useRouter } from 'next/navigation';

export function YearMenu({ name, year, years }: { name: string; year: number; years: number[] }) {
  const router = useRouter();
  // someone can open a year that is not in the list, such as one before they joined
  const all = [...new Set([year, ...years])].sort((a, b) => b - a);
  return (
    <select className="pick" aria-label="Year" value={year} onChange={(event) => router.push(`/u/${name}/${event.target.value}`)}>
      {all.map((y) => <option key={y}>{y}</option>)}
    </select>
  );
}
