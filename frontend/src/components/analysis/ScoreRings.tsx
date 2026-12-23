import { scoreBand, scoreColor } from '../../lib/score'
import type { Breakdown } from '../../lib/types'
import RingGauge from '../RingGauge'

const percent = (value: number | null | undefined) =>
  value === null || value === undefined ? null : value * 100

export default function ScoreRings({
  breakdown,
  overall,
}: {
  breakdown: Breakdown
  overall: number
}) {
  const { skill_coverage: skills, semantic_similarity: semantic } = breakdown.components
  const insights = breakdown.insights

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-6">
      <div className="flex flex-wrap items-center justify-center gap-x-10 gap-y-6 md:justify-start">
        <div className="flex flex-col items-center gap-3">
          <RingGauge value={overall} label="Overall match" size={170} stroke={15} big />
          <span
            className="rounded-full px-3 py-1 text-xs font-semibold text-white"
            style={{ backgroundColor: scoreColor(overall) }}
          >
            {scoreBand(overall)}
          </span>
        </div>

        <div className="flex flex-wrap justify-center gap-6">
          <RingGauge value={percent(skills.value)} label="Skills" />
          <RingGauge value={percent(semantic.normalized)} label="Meaning (semantic)" />
          {insights && (
            <>
              <RingGauge value={percent(insights.keywords.score)} label="Keywords" />
              <RingGauge value={percent(insights.experience.score)} label="Experience" />
            </>
          )}
        </div>
      </div>
      <p className="mt-5 text-xs text-slate-500">
        Overall = {Math.round(skills.weight * 100)}% skills + {Math.round(semantic.weight * 100)}%
        semantic similarity. Keywords and experience are shown for context and do not change the
        overall score. “n/a” means the posting or resume did not contain enough to measure it.
      </p>
    </section>
  )
}
