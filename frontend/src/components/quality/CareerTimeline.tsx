import type { TimelineGap, TimelineItem } from '../../lib/types'

const toIndex = (value: string): number => {
  const [year, month] = value.split('-').map(Number)
  return year * 12 + (month - 1)
}

const monthLabel = (value: string): string => {
  const [year, month] = value.split('-').map(Number)
  return new Date(year, month - 1, 1).toLocaleDateString(undefined, {
    month: 'short',
    year: 'numeric',
  })
}

const KIND_STYLE = {
  experience: 'bg-indigo-500',
  education: 'bg-emerald-500',
} as const

export default function CareerTimeline({
  items,
  gaps,
}: {
  items: TimelineItem[]
  gaps: TimelineGap[]
}) {
  if (items.length === 0) {
    return (
      <p className="text-sm text-slate-500">
        No dated roles or education could be read, so there is nothing to draw. Use
        “Mon YYYY – Mon YYYY” date ranges so parsers can read them.
      </p>
    )
  }

  const first = Math.min(...items.map((item) => toIndex(item.start)))
  const last = Math.max(...items.map((item) => toIndex(item.end)))
  const span = Math.max(last - first + 1, 1)
  const firstYear = Math.floor(first / 12)
  const lastYear = Math.floor(last / 12)
  const step = lastYear - firstYear > 10 ? 2 : 1
  const years: number[] = []
  for (let year = firstYear; year <= lastYear + 1; year += step) years.push(year)

  const place = (start: string, end: string) => ({
    left: `${((toIndex(start) - first) / span) * 100}%`,
    width: `${Math.max(((toIndex(end) - toIndex(start) + 1) / span) * 100, 1.5)}%`,
  })
  const tick = (year: number) => `${((year * 12 - first) / span) * 100}%`

  return (
    <div className="space-y-4">
      <div
        className="overflow-x-auto"
        tabIndex={0}
        role="region"
        aria-label="Career timeline chart (scrolls sideways on small screens)"
      >
        <div className="min-w-[560px] space-y-2">
          <div className="relative ml-[11.25rem] h-5 text-xs text-slate-500">
            {years.map((year) => {
              const offset = (year * 12 - first) / span
              if (offset < 0 || offset > 1) return null
              return (
                <span key={year} className="absolute -translate-x-1/2" style={{ left: tick(year) }}>
                  {year}
                </span>
              )
            })}
          </div>

          {items.map((item, index) => (
            <div key={`${item.label}-${index}`} className="flex items-center gap-3">
              <div className="w-[10.5rem] shrink-0 text-right">
                <p className="truncate text-xs font-medium text-slate-800" title={item.label}>
                  {item.label}
                </p>
                <p className="text-[11px] text-slate-500">
                  {monthLabel(item.start)} – {item.ongoing && item.kind === 'experience' ? 'Present' : monthLabel(item.end)}
                </p>
              </div>
              <div className="relative h-6 flex-1 rounded bg-slate-100">
                {years.map((year) => {
                  const offset = (year * 12 - first) / span
                  return offset > 0 && offset < 1 ? (
                    <span
                      key={year}
                      className="absolute top-0 h-full w-px bg-slate-200"
                      style={{ left: tick(year) }}
                    />
                  ) : null
                })}
                <div
                  className={`absolute top-1 h-4 rounded ${KIND_STYLE[item.kind]}`}
                  style={place(item.start, item.end)}
                  title={`${item.months} month${item.months === 1 ? '' : 's'}`}
                />
              </div>
            </div>
          ))}

          {gaps.length > 0 && (
            <div className="flex items-center gap-3">
              <div className="w-[10.5rem] shrink-0 text-right text-xs font-medium text-amber-700">
                Employment gaps
              </div>
              <div className="relative h-6 flex-1 rounded bg-slate-100">
                {gaps.map((gap) => (
                  <div
                    key={gap.start}
                    className="absolute top-1 h-4 rounded bg-amber-600"
                    style={place(gap.start, gap.end)}
                    title={`${gap.months}-month gap`}
                  />
                ))}
              </div>
            </div>
          )}
        </div>
      </div>

      <div className="flex flex-wrap gap-4 text-xs text-slate-600">
        <span className="flex items-center gap-1.5">
          <span className="h-3 w-3 rounded bg-indigo-500" /> Work experience
        </span>
        <span className="flex items-center gap-1.5">
          <span className="h-3 w-3 rounded bg-emerald-500" /> Education
        </span>
        {gaps.length > 0 && (
          <span className="flex items-center gap-1.5">
            <span className="h-3 w-3 rounded bg-amber-600" /> Gap over 6 months
          </span>
        )}
      </div>

      {gaps.length > 0 && (
        <ul className="space-y-1 text-sm text-amber-700">
          {gaps.map((gap) => (
            <li key={gap.start}>
              Gap of {gap.months} months ({monthLabel(gap.start)} – {monthLabel(gap.end)}).
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
