import { headers } from 'next/headers';
import { RecapPage } from '../../../components/RecapPage';
import { getRecap, visitorAddress } from '../../../lib/api';
import { daysInYear, openingYear } from '../../../lib/dates';
import { getViewer } from '../../../lib/viewer';

export default async function LatestYear({ params }: PageProps<'/u/[name]'>) {
  const { name } = await params;
  const visitor = visitorAddress(await headers());
  const { session, invite } = await getViewer(name);
  const today = new Date();
  return <RecapPage key={name} name={name} days={daysInYear(openingYear(today), today)} invite={invite} reply={getRecap(name, null, visitor, session)} />;
}
