import { cookies } from 'next/headers';
import { HomeAccount } from '../components/Account';
import { Hello } from '../components/Hello';
import { NameForm } from '../components/NameForm';
import { canSignIn } from '../lib/oauth';
import { SESSION, unseal, type Session } from '../lib/session';

export default async function Home({ searchParams }: PageProps<'/'>) {
  const session = unseal<Session>((await cookies()).get(SESSION)?.value);
  const failed = (await searchParams)['sign-in'] === 'failed';
  return (
    <Hello title={<>Git <span className="gold">Wrapped</span></>} mood="large" snowman="still">
      <p>A year well spent. Probably.</p>
      <NameForm button="Let's see" />
      {canSignIn() && <HomeAccount login={session?.login} failed={failed} />}
    </Hello>
  );
}
