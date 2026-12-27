const FIRST_YEAR = 2025; // the site starts here, though the api goes back further
const DAY = 86_400_000;

/** Whether the address has a year the site shows. */
export function isYear(text: string, today: Date) {
  return /^\d{4}$/.test(text) && Number(text) >= FIRST_YEAR && Number(text) <= today.getUTCFullYear();
}

/** The year a recap opens on without one in the address. January still shows last year, like the api. */
export function openingYear(today: Date) {
  return today.getUTCMonth() === 0 ? today.getUTCFullYear() - 1 : today.getUTCFullYear();
}

/** The other year someone can look at: last year, or back to the latest one. Null if they have nothing there. */
export function otherYear(year: number, activeYears: number[], today: Date) {
  const latest = openingYear(today);
  const other = year === latest ? latest - 1 : latest;
  return other >= FIRST_YEAR && activeYears.includes(other) ? other : null;
}

/** Days in the year so far, or in the whole year once it is over. */
export function daysInYear(year: number, today: Date) {
  const end = Math.min(Date.UTC(year + 1, 0, 1), today.getTime());
  return Math.ceil((end - Date.UTC(year, 0, 1)) / DAY);
}
