/** Tells the page that started the sign-in where to go, then closes this window. An empty address means stay. */
export const closingPage = (to: string) => `<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width">
<title>Git Wrapped</title>
<style>body { display: grid; place-items: center; min-height: 90vh; background: #22334a; color: #f8ecd8; font: 18px system-ui; }</style>
<body><p hidden>All done here. You can close this window.</p>
<script>
  const to = ${JSON.stringify(to).replaceAll('<', '\\u003c')};
  const tabs = new BroadcastChannel('sign-in');
  // no answer means the other page is gone, so carry on in this window
  const alone = setTimeout(() => location.replace(to || '/'), 1000);
  tabs.onmessage = () => {
    clearTimeout(alone);
    document.querySelector('p').hidden = false; // some browsers will not let a window close itself
    window.close();
  };
  tabs.postMessage({ to });
</script>`;
