'use client';

import { useRouter } from 'next/navigation';
import type { SubmitEvent } from 'react';

export function NameForm({ button }: { button: string }) {
  const router = useRouter();

  function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    const name = String(new FormData(event.currentTarget).get('user')).replace(/[^a-z0-9-]/gi, '');
    if (name) router.push(`/u/${name}`);
  }

  return (
    <form onSubmit={submit}>
      <label>
        <span>@</span>
        <input
          name="user"
          aria-label="GitHub username"
          placeholder="github-username"
          autoComplete="off"
          autoCapitalize="none"
          spellCheck={false}
          maxLength={39}
        />
      </label>
      <button className="go">{button}</button>
    </form>
  );
}
