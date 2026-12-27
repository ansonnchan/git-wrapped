import type { Metadata } from 'next';
import { headers } from 'next/headers';
import { RecapPage } from '../../../components/RecapPage';
import { getRecap, visitorAddress } from '../../../lib/api';
import { daysInYear, openingYear } from '../../../lib/dates';

export async function generateMetadata({ params }: PageProps<'/u/[name]'>): Promise<Metadata> {
  return { title: `@${(await params).name} · Git Wrapped` };
}

export default async function LatestYear({ params }: PageProps<'/u/[name]'>) {
  const { name } = await params;
  const visitor = visitorAddress(await headers());
  const today = new Date();
  return <RecapPage key={name} name={name} days={daysInYear(openingYear(today), today)} reply={getRecap(name, null, visitor)} />;
}
