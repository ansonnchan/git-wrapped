import type { Metadata } from 'next';
import { headers } from 'next/headers';
import { redirect } from 'next/navigation';
import { RecapPage } from '../../../../components/RecapPage';
import { getRecap, visitorAddress } from '../../../../lib/api';
import { daysInYear, isYear } from '../../../../lib/dates';

export async function generateMetadata({ params }: PageProps<'/u/[name]/[year]'>): Promise<Metadata> {
  const { name, year } = await params;
  return { title: `@${name}, ${year} · Git Wrapped` };
}

export default async function Year({ params }: PageProps<'/u/[name]/[year]'>) {
  const { name, year } = await params;
  const today = new Date();
  if (!isYear(year, today)) redirect(`/u/${name}`);

  const visitor = visitorAddress(await headers());
  return <RecapPage key={`${name}/${year}`} name={name} days={daysInYear(Number(year), today)} reply={getRecap(name, year, visitor)} />;
}
