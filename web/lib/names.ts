/** The username in what someone typed or pasted, such as "@octocat" or a profile link. Null if it cannot be one. */
export function readName(typed: string) {
  const name = typed
    .trim()
    .replace(/^(https?:\/\/)?(www\.)?github\.com\//i, '')
    .replace(/^@/, '')
    .replace(/\/$/, '');
  return /^[A-Za-z0-9-]{1,39}$/.test(name) ? name : null;
}
