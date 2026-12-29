import { SignIn } from './SignIn';

const SignOut = () => (
  <form className="sign-out" action="/auth/logout" method="post">
    <button>Sign out</button>
  </form>
);

/** The line on a recap about private activity. */
export function Account({ included, invite }: { included: boolean; invite: boolean }) {
  if (included) return <div className="account">Includes private activity · <SignOut /></div>;
  if (invite) return <div className="account">Is this you? <SignIn /></div>;
  return null;
}

/** The line on the home page. */
export function HomeAccount({ login, failed }: { login?: string; failed: boolean }) {
  if (login) return <div className="account">Signed in as <a href={`/u/${login}`}>@{login}</a> · <SignOut /></div>;
  return (
    <div className="account">
      {failed && <span role="alert">that sign-in didn’t work. </span>}
      <SignIn />
    </div>
  );
}
