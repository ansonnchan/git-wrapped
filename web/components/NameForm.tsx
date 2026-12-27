'use client';

import { useRouter } from 'next/navigation';
import { useRef, useState, type SubmitEvent } from 'react';
import { readName } from '../lib/names';

export function NameForm({ button }: { button: string }) {
  const router = useRouter();
  const input = useRef<HTMLInputElement>(null);
  const [problem, setProblem] = useState('');

  function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    const typed = input.current!.value;
    const name = readName(typed);
    if (name) return router.push(`/u/${name}`);
    setProblem(typed.trim() ? 'that’s not how github spells names.' : 'i’ll need a name first.');
    input.current!.focus();
  }

  return (
    <form onSubmit={submit} noValidate>
      <label>
        <span>@</span>
        <input
          ref={input}
          aria-label="GitHub username"
          aria-describedby="name-problem"
          aria-invalid={problem !== ''}
          placeholder="github-username"
          autoComplete="off"
          autoCapitalize="none"
          spellCheck={false}
          onChange={() => setProblem('')}
        />
      </label>
      <button className="icon" aria-label={button} title={button}>
        <svg className="line-icon" viewBox="0 0 20 20" aria-hidden="true"><path d="M3 10h14M11 4l6 6-6 6" /></svg>
      </button>
      <span id="name-problem" className="problem" role="alert">{problem}</span>
    </form>
  );
}
