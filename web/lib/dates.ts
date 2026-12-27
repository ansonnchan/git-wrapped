const FIRST_YEAR = 1970; // same as the api
const DAY = 86_400_000;

/** Whether the address has a year the api accepts. */
export function isYear(text: string, today: Date) {
  return /^\d{4}$/.test(text) && Number(text) >= FIRST_YEAR && Number(text) <= today.getUTCFullYear();
}

/** The year a recap opens on without one in the address. January still shows last year, like the api. */
export function openingYear(today: Date) {
  return today.getUTCMonth() === 0 ? today.getUTCFullYear() - 1 : today.getUTCFullYear();
}

/** Days in the year so far, or in the whole year once it is over. */
export function daysInYear(year: number, today: Date) {
  const end = Math.min(Date.UTC(year + 1, 0, 1), today.getTime());
  return Math.ceil((end - Date.UTC(year, 0, 1)) / DAY);
}
