import { Link } from 'react-router-dom'
import { formatDate } from '../../lib/format'
import { scoreBand, scoreColor } from '../../lib/score'
import type { LatestAnalysis } from '../../lib/types'
import SkillChips from '../SkillChips'
import RingGauge from '../RingGauge'

export default function LatestAnalysisCard({ latest }: { latest: LatestAnalysis }) {
  const coverage = latest.skill_coverage === null ? null : latest.skill_coverage * 100

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
            Latest analysis
          </p>
          <h2 className="text-lg font-semibold text-slate-900">
            {latest.job_title || 'Untitled role'}
          </h2>
          <p className="text-sm text-slate-500">
            {latest.resume_filename} · {formatDate(latest.created_at)}
          </p>
        </div>
        <Link
          to={`/analyses/${latest.id}`}
          className="rounded-md bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700"
        >
          View full report
        </Link>
      </div>

      <div className="mt-6 grid gap-8 md:grid-cols-[auto_1fr]">
        <div className="flex flex-col items-center gap-3">
          <RingGauge value={latest.overall_score} label="Overall match" size={160} stroke={14} big />
          <span
            className="rounded-full px-3 py-1 text-xs font-semibold text-white"
            style={{ backgroundColor: scoreColor(latest.overall_score) }}
          >
            {scoreBand(latest.overall_score)}
          </span>
        </div>

        <div className="space-y-5">
          <div className="flex flex-wrap gap-8">
            <RingGauge
              value={coverage}
              label={
                latest.required_count === 0
                  ? 'Skills match (no known skills in job)'
                  : `Skills match (${latest.matched_count}/${latest.required_count})`
              }
            />
            <RingGauge value={latest.semantic_score * 100} label="Semantic match" />
          </div>

          {latest.potential_gain !== null && latest.potential_gain > 0 && (
            <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-900">
              <span className="font-semibold">
                Up to +{latest.potential_gain.toFixed(1)} points
              </span>{' '}
              if your resume covered all {latest.missing_skills.length} missing skills, with
              semantic similarity unchanged. This is a calculation from the scoring formula,
              not a prediction.
            </div>
          )}

          <div className="space-y-2">
            <p className="text-sm font-medium text-slate-700">Missing for this role</p>
            <SkillChips
              skills={latest.missing_skills}
              tone="bad"
              emptyText="No missing skills detected."
            />
          </div>
        </div>
      </div>
      <p className="mt-5 text-xs text-slate-500">
        Labels are visual guidance only; the score weights are heuristics, not calibrated
        hiring thresholds.
      </p>
    </section>
  )
}
