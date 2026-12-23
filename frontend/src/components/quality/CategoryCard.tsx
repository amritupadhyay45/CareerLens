import type { QualityCategory } from '../../lib/types'

const BAR = {
  good: 'bg-green-600',
  warn: 'bg-amber-600',
  bad: 'bg-red-600',
  not_applicable: 'bg-slate-300',
} as const

const LABEL = {
  good: 'Good',
  warn: 'Needs work',
  bad: 'Weak',
  not_applicable: 'Not scored',
} as const

export default function CategoryCard({ category }: { category: QualityCategory }) {
  const percent = category.applicable ? (category.score / category.max) * 100 : 0

  return (
    <article className="space-y-3 rounded-xl border border-slate-200 bg-white p-5">
      <div className="flex items-start justify-between gap-3">
        <div>
          <h3 className="font-semibold text-slate-900">{category.title}</h3>
          <p className="text-xs text-slate-500">{LABEL[category.status]}</p>
        </div>
        <p className="text-sm font-semibold text-slate-800">
          {category.applicable ? `${category.score}/${category.max}` : 'n/a'}
        </p>
      </div>

      <div
        className="h-2 overflow-hidden rounded-full bg-slate-100"
        role="progressbar"
        aria-label={`${category.title} score`}
        aria-valuenow={category.applicable ? category.score : undefined}
        aria-valuemin={0}
        aria-valuemax={category.max}
      >
        <div
          className={`h-full rounded-full ${BAR[category.status]}`}
          style={{ width: `${percent}%` }}
        />
      </div>

      {category.applicable ? (
        <ul className="space-y-1.5 text-sm">
          {category.findings.map((finding, index) => (
            <li key={index} className="flex gap-2">
              <span
                aria-label={finding.ok ? 'passed' : 'needs attention'}
                className={`mt-0.5 shrink-0 font-bold ${finding.ok ? 'text-green-700' : 'text-red-600'}`}
              >
                {finding.ok ? '✓' : '✕'}
              </span>
              <span className="text-slate-700">{finding.text}</span>
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-sm text-slate-500">
          Not enough information in this resume to judge this, so it is left out of the total.
        </p>
      )}
    </article>
  )
}
