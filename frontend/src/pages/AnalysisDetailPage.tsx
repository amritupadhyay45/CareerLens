import { useState } from 'react'
import type { ReactNode } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import Alert from '../components/Alert'
import CategoryRadar from '../components/analysis/CategoryRadar'
import HighlightedJob from '../components/analysis/HighlightedJob'
import ScoreBreakdown from '../components/analysis/ScoreBreakdown'
import ScoreRings from '../components/analysis/ScoreRings'
import SignalsPanel from '../components/analysis/SignalsPanel'
import SkillComparisonTable from '../components/analysis/SkillComparisonTable'
import SkillSplitDonut from '../components/analysis/SkillSplitDonut'
import ChatPanel from '../components/chat/ChatPanel'
import SkillChips from '../components/SkillChips'
import Spinner from '../components/Spinner'
import { useFetch } from '../hooks/useFetch'
import { api } from '../lib/api'
import { getErrorMessage } from '../lib/errors'
import { formatDate, formatPercent } from '../lib/format'
import { downloadAnalysisReport } from '../lib/report'
import type { Analysis, Passage } from '../lib/types'

const PRIORITY_STYLES = {
  high: 'bg-red-50 text-red-700 ring-red-200',
  medium: 'bg-amber-50 text-amber-700 ring-amber-200',
  low: 'bg-slate-100 text-slate-600 ring-slate-200',
} as const

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="space-y-3 rounded-xl border border-slate-200 bg-white p-5">
      <h2 className="text-sm font-semibold text-slate-800">{title}</h2>
      {children}
    </section>
  )
}

function WeightedBar({
  label,
  value,
  weight,
  detail,
}: {
  label: string
  value: number | null
  weight: number
  detail: string
}) {
  return (
    <div className="space-y-1">
      <div className="flex justify-between text-sm">
        <span className="font-medium text-slate-700">
          {label} <span className="text-slate-500">(weight {formatPercent(weight)})</span>
        </span>
        <span className="text-slate-600">{value === null ? 'n/a' : formatPercent(value)}</span>
      </div>
      <div className="h-2 overflow-hidden rounded-full bg-slate-100">
        <div
          className="h-full rounded-full bg-indigo-500"
          style={{ width: `${(value ?? 0) * 100}%` }}
        />
      </div>
      <p className="text-xs text-slate-500">{detail}</p>
    </div>
  )
}

function PassageList({ passages }: { passages: Passage[] }) {
  return (
    <ul className="space-y-3">
      {passages.map((passage, index) => (
        <li key={index} className="space-y-2 rounded-lg bg-slate-50 p-3 text-xs">
          <p className="text-slate-500">Similarity {passage.similarity.toFixed(2)}</p>
          <p>
            <span className="font-semibold text-slate-700">Job: </span>
            <span className="whitespace-pre-line text-slate-600">
              {passage.job_passage.slice(0, 300)}
            </span>
          </p>
          <p>
            <span className="font-semibold text-slate-700">Closest resume text: </span>
            <span className="whitespace-pre-line text-slate-600">
              {passage.resume_passage.slice(0, 300)}
            </span>
          </p>
        </li>
      ))}
    </ul>
  )
}

export default function AnalysisDetailPage() {
  const { id } = useParams()
  const navigate = useNavigate()
  const { data: analysis, error, loading, setData } = useFetch<Analysis>(`/analyses/${id}`)
  const [generating, setGenerating] = useState(false)
  const [rerunning, setRerunning] = useState(false)
  const [downloading, setDownloading] = useState(false)
  const [actionError, setActionError] = useState<string | null>(null)

  if (loading) return <Spinner label="Loading analysis" />
  if (error || !analysis) return <Alert>{error ?? 'Analysis not found.'}</Alert>

  const { breakdown, recommendations } = analysis
  const { insights } = breakdown
  const { skill_coverage: skills, semantic_similarity: semantic } = breakdown.components

  const handleGenerate = async () => {
    setActionError(null)
    setGenerating(true)
    try {
      const { data } = await api.post<Analysis>(`/analyses/${analysis.id}/recommendations`)
      setData(data)
    } catch (err) {
      setActionError(getErrorMessage(err, 'Could not generate recommendations.'))
    } finally {
      setGenerating(false)
    }
  }

  const handleRerun = async () => {
    setActionError(null)
    setRerunning(true)
    try {
      const { data } = await api.post<Analysis>(`/analyses/${analysis.id}/rerun`)
      setData(data)
    } catch (err) {
      setActionError(getErrorMessage(err, 'Could not re-run this analysis.'))
    } finally {
      setRerunning(false)
    }
  }

  const handleReport = async () => {
    setActionError(null)
    setDownloading(true)
    try {
      await downloadAnalysisReport(analysis.id, analysis.job_title)
    } catch (err) {
      setActionError(getErrorMessage(err, 'Could not build the report.'))
    } finally {
      setDownloading(false)
    }
  }

  const handleDelete = async () => {
    if (!window.confirm('Delete this analysis?')) return
    try {
      await api.delete(`/analyses/${analysis.id}`)
      navigate('/')
    } catch (err) {
      setActionError(getErrorMessage(err, 'Delete failed.'))
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <Link to="/" className="text-sm text-indigo-600 hover:underline">
            ← Dashboard
          </Link>
          <h1 className="mt-1 text-2xl font-semibold text-slate-900">
            {analysis.job_title || 'Untitled role'}
          </h1>
          <p className="text-sm text-slate-500">{formatDate(analysis.created_at)}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link
            to={`/applications?new=1&analysis=${analysis.id}&role=${encodeURIComponent(analysis.job_title ?? '')}`}
            className="rounded-md border border-slate-300 px-3 py-1.5 text-sm text-slate-700 hover:bg-slate-100"
          >
            Track application
          </Link>
          <Link
            to={`/analyses/${analysis.id}/optimize`}
            className="rounded-md bg-indigo-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-indigo-700"
          >
            Optimize my resume
          </Link>
          <button
            type="button"
            onClick={handleReport}
            disabled={downloading}
            className="rounded-md border border-slate-300 px-3 py-1.5 text-sm text-slate-700 hover:bg-slate-100 disabled:opacity-60"
          >
            {downloading ? 'Building report…' : 'Download report'}
          </button>
          <button
            type="button"
            onClick={handleRerun}
            disabled={rerunning}
            className="rounded-md border border-slate-300 px-3 py-1.5 text-sm text-slate-700 hover:bg-slate-100 disabled:opacity-60"
          >
            {rerunning ? 'Re-running…' : 'Re-run'}
          </button>
          <button
            type="button"
            onClick={handleDelete}
            className="rounded-md border border-red-200 px-3 py-1.5 text-sm text-red-700 hover:bg-red-50"
          >
            Delete
          </button>
        </div>
      </div>

      {actionError && <Alert>{actionError}</Alert>}
      {breakdown.notes.map((note) => (
        <Alert key={note} kind="info">
          {note}
        </Alert>
      ))}
      {!breakdown.scoring && (
        <Alert kind="info">
          This analysis was scored with the earlier two-part formula (60% skills + 40% semantic).
          Use Re-run to score it with the six-component ATS-style model; the number will change
          and your AI recommendations are kept.
        </Alert>
      )}
      {breakdown.scoring && !insights && (
        <Alert kind="info">
          This analysis was saved before the detailed insights existed. Use Re-run to add them.
        </Alert>
      )}

      <ScoreRings breakdown={breakdown} overall={analysis.overall_score} />

      <div className="grid gap-6 lg:grid-cols-2">
        {breakdown.scoring ? (
          <div className="lg:col-span-2">
            <Section title="How the ATS-style score is built">
              <ScoreBreakdown scoring={breakdown.scoring} />
            </Section>
          </div>
        ) : (
          <Section title="How the score was calculated">
            <WeightedBar
              label="Skill coverage"
              value={skills.value}
              weight={skills.weight}
              detail={
                skills.required_count === 0
                  ? 'No known skills found in the job description.'
                  : `${skills.matched_count} of ${skills.required_count} skills from the job description appear in your resume.`
              }
            />
            <WeightedBar
              label="Semantic similarity"
              value={semantic.normalized}
              weight={semantic.weight}
              detail={`Raw cosine similarity ${semantic.raw_cosine.toFixed(2)}, rescaled from ${semantic.floor} to ${semantic.ceiling}.`}
            />
            <p className="text-xs text-slate-500">
              Weights and rescaling bounds are fixed heuristics, not trained values.
            </p>
          </Section>
        )}

        {insights ? (
          <Section title="Matched, missing and extra skills">
            <SkillSplitDonut split={insights.skill_split} />
          </Section>
        ) : (
          <div className="space-y-6">
            <Section title="Skills you have">
              <SkillChips
                skills={breakdown.matched_skills}
                tone="good"
                emptyText="No matching skills found."
              />
            </Section>
            <Section title="Skills missing from your resume">
              <SkillChips skills={breakdown.missing_skills} tone="bad" emptyText="Nothing missing." />
            </Section>
          </div>
        )}
      </div>

      {insights && (
        <>
          <div className="grid gap-6 lg:grid-cols-2">
            <Section title="Coverage by skill category">
              <CategoryRadar categories={insights.category_coverage} />
            </Section>
            <Section title="Experience, work policy and keywords">
              <SignalsPanel insights={insights} />
            </Section>
          </div>

          <Section title="Skill comparison">
            <SkillComparisonTable rows={insights.skill_table} />
          </Section>

          <Section title="Job description with your skills highlighted">
            <HighlightedJob text={analysis.job_description} spans={insights.job_highlights} />
          </Section>
        </>
      )}

      {breakdown.related_skills.length > 0 && (
        <Section title="Related skills you already have">
          <ul className="space-y-1 text-sm text-slate-700">
            {breakdown.related_skills.map((item) => (
              <li key={item.missing_skill}>
                <strong>{item.missing_skill}</strong> is close in meaning to{' '}
                <strong>{item.similar_resume_skill}</strong> on your resume (similarity{' '}
                {item.similarity.toFixed(2)}).
              </li>
            ))}
          </ul>
        </Section>
      )}

      <div className="grid gap-6 md:grid-cols-2">
        <Section title="Best-matching passages">
          <PassageList passages={breakdown.top_matching_passages} />
        </Section>
        {breakdown.weakest_passages.length > 0 && (
          <Section title="Least-covered parts of the job">
            <PassageList passages={breakdown.weakest_passages} />
          </Section>
        )}
      </div>

      <Section title="AI recommendations">
        {!recommendations && (
          <div className="space-y-3">
            <p className="text-sm text-slate-600">
              Get an explanation of each skill gap and concrete resume improvements, generated
              by Gemini from the results above.
            </p>
            <button
              type="button"
              onClick={handleGenerate}
              disabled={generating}
              className="rounded-md bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-60"
            >
              {generating ? 'Generating…' : 'Generate recommendations'}
            </button>
          </div>
        )}

        {recommendations && (
          <div className="space-y-5">
            {recommendations.content.overall_assessment && (
              <div className="rounded-lg border border-indigo-200 bg-indigo-50 p-4 text-sm text-slate-800">
                <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-indigo-700">
                  Overall assessment
                </p>
                {recommendations.content.overall_assessment}
              </div>
            )}
            <p className="text-sm text-slate-700">{recommendations.content.summary}</p>

            {recommendations.content.strengths && recommendations.content.strengths.length > 0 && (
              <div className="space-y-3">
                <h3 className="text-sm font-medium text-slate-800">
                  Strengths, with evidence from your resume
                </h3>
                {recommendations.content.strengths.map((strength) => (
                  <div key={strength.title} className="rounded-lg bg-slate-50 p-3 text-sm">
                    <p className="font-semibold text-slate-800">{strength.title}</p>
                    <blockquote className="my-2 border-l-4 border-green-600 pl-3 italic text-slate-600">
                      “{strength.evidence_quote}”
                    </blockquote>
                    <p className="text-slate-600">{strength.why_it_matters}</p>
                  </div>
                ))}
                {(recommendations.meta?.strengths_dropped ?? 0) > 0 && (
                  <p className="text-xs text-slate-500">
                    {recommendations.meta?.strengths_dropped} suggested strength(s) were removed
                    because their quote could not be found in your resume.
                  </p>
                )}
              </div>
            )}
            {!recommendations.content.strengths && (
              <p className="text-xs text-slate-500">
                These recommendations were generated before strengths existed. Use Regenerate to
                add an overall assessment and strengths with evidence.
              </p>
            )}

            {recommendations.content.skill_gap_explanations.length > 0 && (
              <div className="space-y-3">
                <h3 className="text-sm font-medium text-slate-800">Skill gaps</h3>
                {recommendations.content.skill_gap_explanations.map((gap) => (
                  <div key={gap.skill} className="rounded-lg bg-slate-50 p-3 text-sm">
                    <p className="font-semibold text-slate-800">{gap.skill}</p>
                    <p className="text-slate-600">{gap.why_it_matters}</p>
                    <p className="mt-1 text-slate-600">
                      <span className="font-medium text-slate-700">How to close it: </span>
                      {gap.how_to_close_gap}
                    </p>
                  </div>
                ))}
              </div>
            )}

            {recommendations.content.resume_improvements.length > 0 && (
              <div className="space-y-3">
                <h3 className="text-sm font-medium text-slate-800">Resume improvements</h3>
                {recommendations.content.resume_improvements.map((item, index) => (
                  <div key={index} className="flex gap-3 text-sm">
                    <span
                      className={`h-fit rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset ${PRIORITY_STYLES[item.priority]}`}
                    >
                      {item.priority}
                    </span>
                    <p className="text-slate-700">
                      <span className="font-medium">{item.section}: </span>
                      {item.suggestion}
                    </p>
                  </div>
                ))}
              </div>
            )}

            <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3 text-xs text-slate-500">
              <span>
                Generated by {recommendations.model}. AI suggestions can be wrong; review
                them before using.
              </span>
              <button
                type="button"
                onClick={handleGenerate}
                disabled={generating}
                className="rounded-md border border-slate-300 px-3 py-1 text-slate-700 hover:bg-slate-100 disabled:opacity-60"
              >
                {generating ? 'Regenerating…' : 'Regenerate'}
              </button>
            </div>
          </div>
        )}
      </Section>

      <Section title="Ask about this analysis">
        <ChatPanel analysisId={analysis.id} />
      </Section>
    </div>
  )
}
