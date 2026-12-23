import { scoreBand, scoreColor } from '../../lib/score'
import type { Breakdown } from '../../lib/types'
import RingGauge from '../RingGauge'

const SHORT_LABELS: Record<string, string> = {
  keywords: 'Keywords',
  skills: 'Skills',
  experience: 'Experience',
  education: 'Education',
  structure: 'Structure',
  semantic: 'Meaning',
}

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
  const scoring = breakdown.scoring

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-6">
      <div className="flex flex-wrap items-center justify-center gap-x-10 gap-y-6 md:justify-start">
        <div className="flex flex-col items-center gap-3">
          <RingGauge value={overall} label={scoring ? "ATS-style match score" : "Overall match"} size={170} stroke={15} big />
          <span
            className="rounded-full px-3 py-1 text-xs font-semibold text-white"
            style={{ backgroundColor: scoreColor(overall) }}
          >
            {scoreBand(overall)}
          </span>
        </div>

        <div className="flex flex-wrap justify-center gap-6">
          {scoring ? (
            scoring.components.map((component) => (
              <RingGauge
                key={component.key}
                value={percent(component.value)}
                label={SHORT_LABELS[component.key]}
              />
            ))
          ) : (
            <>
              <RingGauge value={percent(skills.value)} label="Skills" />
              <RingGauge value={percent(semantic.normalized)} label="Meaning (semantic)" />
              {insights && (
                <>
                  <RingGauge value={percent(insights.keywords.score)} label="Keywords" />
                  <RingGauge value={percent(insights.experience.score)} label="Experience" />
                </>
              )}
            </>
          )}
        </div>
      </div>
      <p className="mt-5 text-xs text-slate-600">
        {scoring
          ? 'Each ring is one component of the score: keywords 30, skills 25, experience 20, education 10, structure 10, semantic 5 (details below). “n/a” means the posting or resume did not contain enough to measure it.'
          : `Overall = ${Math.round(skills.weight * 100)}% skills + ${Math.round(semantic.weight * 100)}% semantic similarity. Keywords and experience are shown for context and do not change the overall score. “n/a” means the posting or resume did not contain enough to measure it.`}
      </p>
    </section>
  )
}
