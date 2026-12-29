import { cookies, headers } from 'next/headers';
import { redirect } from 'next/navigation';
import { RecapPage } from '../../../../components/RecapPage';
import { getRecap, visitorAddress } from '../../../../lib/api';
import { SESSION, unseal, type Session } from '../../../../lib/session';
import { daysInYear, isYear } from '../../../../lib/dates';

export default async function Year({ params }: PageProps<'/u/[name]/[year]'>) {
  const { name, year } = await params;
  const today = new Date();
  if (!isYear(year, today)) redirect(`/u/${name}`);

  const visitor = visitorAddress(await headers());
  const session = unseal<Session>((await cookies()).get(SESSION)?.value);
  return <RecapPage key={`${name}/${year}`} name={name} days={daysInYear(Number(year), today)} reply={getRecap(name, year, visitor, session)} />;
}
