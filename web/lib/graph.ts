export type Day = { date: string; count: number };
export type Cell = { row: number; level: number; future: boolean };
export type Half = { months: { name: string; column: number; row: number }[]; columns: Cell[][] };

const DAY = 86_400_000;

/** The year as two half-year graphs, with a column for each week starting on Sunday. */
export function yearGraph(year: number, days: Day[]): [Half, Half] {
  const counts = new Map(days.map((day) => [day.date, day.count]));
  const busy = days.map((day) => day.count).filter(Boolean).sort((a, b) => a - b);
  // four shades, split so each covers about a quarter of the active days
  const cuts = [0.25, 0.5, 0.75].map((share) => busy[Math.floor(busy.length * share)]);
  const level = (count: number) => (count ? 1 + cuts.filter((cut) => count > cut).length : 0);

  function half(from: number, to: number): Half {
    const first = Date.UTC(year, from, 1);
    const offset = new Date(first).getUTCDay();
    const result: Half = { months: [], columns: [] };
    for (let time = first, i = offset; time < Date.UTC(year, to, 1); time += DAY, i++) {
      const date = new Date(time);
      const column = Math.floor(i / 7);
      const row = i % 7;
      if (date.getUTCDate() === 1) {
        result.months.push({ name: date.toLocaleDateString('en-US', { month: 'short', timeZone: 'UTC' }), column, row });
      }
      const count = counts.get(date.toISOString().slice(0, 10));
      (result.columns[column] ??= []).push({ row, level: level(count ?? 0), future: count === undefined });
    }
    return result;
  }
  return [half(0, 6), half(6, 12)];
}
