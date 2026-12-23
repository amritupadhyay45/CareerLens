import type { Insights } from '../../lib/types'
import SkillChips from '../SkillChips'

export default function SignalsPanel({ insights }: { insights: Insights }) {
  const { experience, keywords, job_signals: signals } = insights

  return (
    <div className="space-y-6 text-sm">
      <div className="space-y-1">
        <h3 className="font-medium text-slate-800">Experience</h3>
        <p className="text-slate-700">
          Job asks for{' '}
          <strong>
            {experience.required_years === null ? 'no stated minimum' : `${experience.required_years}+ years`}
          </strong>
          . Your resume shows{' '}
          <strong>
            {experience.resume_years === null ? 'no readable duration' : `${experience.resume_years} years`}
          </strong>
          {experience.basis ? ` (${experience.basis})` : ''}.
        </p>
        <p className="text-xs text-slate-500">
          {experience.note} Year-only date ranges count as whole calendar years, so this is an
          estimate.
        </p>
      </div>

      {signals.work_policy.length > 0 && (
        <div className="space-y-1">
          <h3 className="font-medium text-slate-800">Work policy mentioned in the posting</h3>
          <SkillChips skills={signals.work_policy} />
        </div>
      )}

      <div className="space-y-3">
        <h3 className="font-medium text-slate-800">
          Other keywords{' '}
          <span className="font-normal text-slate-500">
            (words from the posting that are not in the skill list)
          </span>
        </h3>
        {keywords.score === null ? (
          <p className="text-xs text-slate-500">
            Too few distinctive keywords in this posting to score them. Longer postings give a
            more reliable result.
          </p>
        ) : (
          <p className="text-xs text-slate-500">
            {keywords.matched.length} of {keywords.total} found in your resume. This compares
            words, not meaning.
          </p>
        )}
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="space-y-2">
            <p className="text-xs font-medium text-slate-600">In your resume</p>
            <SkillChips skills={keywords.matched} tone="good" emptyText="None" />
          </div>
          <div className="space-y-2">
            <p className="text-xs font-medium text-slate-600">Not found</p>
            <SkillChips skills={keywords.missing} tone="bad" emptyText="None" />
          </div>
        </div>
      </div>
    </div>
  )
}
