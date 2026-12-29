import { cookies, headers } from 'next/headers';
import { RecapPage } from '../../../components/RecapPage';
import { getRecap, visitorAddress } from '../../../lib/api';
import { SESSION, unseal, type Session } from '../../../lib/session';
import { daysInYear, openingYear } from '../../../lib/dates';

export default async function LatestYear({ params }: PageProps<'/u/[name]'>) {
  const { name } = await params;
  const visitor = visitorAddress(await headers());
  const session = unseal<Session>((await cookies()).get(SESSION)?.value);
  const today = new Date();
  return <RecapPage key={name} name={name} days={daysInYear(openingYear(today), today)} reply={getRecap(name, null, visitor, session)} />;
}
