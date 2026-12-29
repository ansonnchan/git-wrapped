import { headers } from 'next/headers';
import { redirect } from 'next/navigation';
import { RecapPage } from '../../../../components/RecapPage';
import { getRecap, visitorAddress } from '../../../../lib/api';
import { daysInYear, isYear } from '../../../../lib/dates';
import { getViewer } from '../../../../lib/viewer';

export default async function Year({ params }: PageProps<'/u/[name]/[year]'>) {
  const { name, year } = await params;
  const today = new Date();
  if (!isYear(year, today)) redirect(`/u/${name}`);

  const visitor = visitorAddress(await headers());
  const { session, invite } = await getViewer(name);
  return <RecapPage key={`${name}/${year}`} name={name} days={daysInYear(Number(year), today)} invite={invite} reply={getRecap(name, year, visitor, session)} />;
}
