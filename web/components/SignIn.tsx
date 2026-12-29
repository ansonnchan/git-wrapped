'use client';

import { useRouter } from 'next/navigation';
import type { MouseEvent } from 'react';

const WIDTH = 520;
const HEIGHT = 720;

/** Opens github in a small window, or a tab on phones. It closes itself, and this page carries on. */
export function SignIn() {
  const router = useRouter();

  function open(event: MouseEvent) {
    const left = Math.round(screenX + (outerWidth - WIDTH) / 2);
    const top = Math.round(screenY + (outerHeight - HEIGHT) / 2);
    // when the window is blocked, the link opens in this tab
    if (!window.open('/auth/login', '_blank', `popup,width=${WIDTH},height=${HEIGHT},left=${left},top=${top}`)) return;
    event.preventDefault();
    const tabs = new BroadcastChannel('sign-in');
    tabs.onmessage = ({ data }: MessageEvent<{ to?: string }>) => {
      if (data.to === undefined) return; // another page's answer
      tabs.postMessage({});
      tabs.close();
      if (data.to) router.push(data.to);
    };
  }

  // a plain link, since next's own would visit the page early
  return <a href="/auth/login" onClick={open}>Sign in with GitHub to include private activity</a>;
}
