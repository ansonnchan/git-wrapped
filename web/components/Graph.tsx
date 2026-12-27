import type { Recap } from '../lib/api';
import { yearGraph } from '../lib/graph';
import { count, yearOf } from '../lib/words';

/** The contribution graph as two half years, side by side when there is room. */
export function Graph({ recap }: { recap: Recap }) {
  const year = yearOf(recap);
  return (
    <div className="graph" role="img" aria-label={`Contribution graph: ${count(recap.active_days, 'active day')} in ${year}`}>
      {yearGraph(year, recap.days).map(({ months, columns }, half) => (
        <svg key={half} viewBox="0 0 324 98">
          {months.map(({ name, column, row }) => (
            <text key={name} x={column * 12 + (row ? 12 : 0)} y="8">{name}</text>
          ))}
          {columns.map((cells, column) => (
            <g key={column} style={{ animationDelay: `${(column + half * 27) * 22}ms` }}>
              {cells.map(({ row, level, future }) => (
                <rect key={row} className={`l${level}`} x={column * 12} y={13 + row * 12} width="10.4" height="10.4" rx="2.6" opacity={future ? 0.35 : 1} />
              ))}
            </g>
          ))}
        </svg>
      ))}
    </div>
  );
}
