const FIRST_YEAR = 2025; // the site starts here, though the api goes back further
const DAY = 86_400_000;

/** Whether the address has a year the site shows. */
export function isYear(text: string, today: Date) {
  return /^\d{4}$/.test(text) && Number(text) >= FIRST_YEAR && Number(text) <= today.getUTCFullYear();
}

/** The year a recap opens on without one in the address. A recap comes out in December, like in the api. */
export function openingYear(today: Date) {
  return today.getUTCMonth() === 11 ? today.getUTCFullYear() : today.getUTCFullYear() - 1;
}

/** The other year someone can look at: this year so far, else last year, or back to the usual one. Null if they have nothing there. */
export function otherYear(year: number, activeYears: number[], today: Date) {
  const usual = openingYear(today);
  const others = year === usual ? [today.getUTCFullYear(), usual - 1] : [usual];
  return others.find((other) => other !== year && other >= FIRST_YEAR && activeYears.includes(other)) ?? null;
}

export const yearName = (year: number, today: Date) => (year === today.getUTCFullYear() ? `${year} so far` : `${year}`);

/** Days in the year so far, or in the whole year once it is over. */
export function daysInYear(year: number, today: Date) {
  const end = Math.min(Date.UTC(year + 1, 0, 1), today.getTime());
  return Math.ceil((end - Date.UTC(year, 0, 1)) / DAY);
}
