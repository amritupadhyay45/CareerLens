import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import Alert from '../components/Alert'
import Spinner from '../components/Spinner'
import { useFetch } from '../hooks/useFetch'
import { api } from '../lib/api'
import { getErrorMessage } from '../lib/errors'
import type { Analysis, Resume } from '../lib/types'

const MIN_JD_LENGTH = 50
const MAX_JD_LENGTH = 10000

export default function NewAnalysisPage() {
  const { data: resumes, error, loading } = useFetch<Resume[]>('/resumes')
  const [searchParams] = useSearchParams()
  const navigate = useNavigate()

  const [selectedResume, setSelectedResume] = useState(searchParams.get('resume') ?? '')
  const [jobTitle, setJobTitle] = useState('')
  const [jobDescription, setJobDescription] = useState('')
  const [submitError, setSubmitError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  if (loading) return <Spinner label="Loading resumes" />
  if (error) return <Alert>{error}</Alert>

  if (resumes && resumes.length === 0) {
    return (
      <div className="space-y-3">
        <h1 className="text-2xl font-semibold text-slate-900">New analysis</h1>
        <Alert kind="info">
          You need a resume first.{' '}
          <Link to="/resumes" className="font-medium underline">
            Upload one
          </Link>
          .
        </Alert>
      </div>
    )
  }

  const resumeId = selectedResume || resumes?.[0]?.id || ''
  const trimmedLength = jobDescription.trim().length
  const canSubmit = !submitting && resumeId !== '' && trimmedLength >= MIN_JD_LENGTH

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault()
    setSubmitError(null)
    setSubmitting(true)
    try {
      const { data } = await api.post<Analysis>('/analyses', {
        resume_id: resumeId,
        job_title: jobTitle.trim() || null,
        job_description: jobDescription.trim(),
      })
      navigate(`/analyses/${data.id}`)
    } catch (err) {
      setSubmitError(getErrorMessage(err, 'Analysis failed.'))
      setSubmitting(false)
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">New analysis</h1>
        <p className="text-sm text-slate-500">
          Paste a job description to see how your resume compares.
        </p>
      </div>

      <form
        onSubmit={handleSubmit}
        className="space-y-5 rounded-xl border border-slate-200 bg-white p-6"
      >
        {submitError && <Alert>{submitError}</Alert>}

        <div className="space-y-1">
          <label htmlFor="resume" className="text-sm font-medium text-slate-700">
            Resume
          </label>
          <select
            id="resume"
            value={resumeId}
            onChange={(e) => setSelectedResume(e.target.value)}
            className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
          >
            {resumes?.map((resume) => (
              <option key={resume.id} value={resume.id}>
                {resume.original_filename}
              </option>
            ))}
          </select>
        </div>

        <div className="space-y-1">
          <label htmlFor="title" className="text-sm font-medium text-slate-700">
            Job title <span className="text-slate-500">(optional)</span>
          </label>
          <input
            id="title"
            type="text"
            maxLength={255}
            value={jobTitle}
            onChange={(e) => setJobTitle(e.target.value)}
            className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
          />
        </div>

        <div className="space-y-1">
          <label htmlFor="jd" className="text-sm font-medium text-slate-700">
            Job description
          </label>
          <textarea
            id="jd"
            rows={12}
            maxLength={MAX_JD_LENGTH}
            value={jobDescription}
            onChange={(e) => setJobDescription(e.target.value)}
            className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
            placeholder="Paste the full job posting, including the requirements section."
          />
          <p
            className={`text-xs ${
              trimmedLength > 0 && trimmedLength < MIN_JD_LENGTH
                ? 'text-amber-700'
                : 'text-slate-500'
            }`}
          >
            {trimmedLength} / {MAX_JD_LENGTH} characters (minimum {MIN_JD_LENGTH}). Longer, more
            detailed postings give a more reliable semantic score.
          </p>
        </div>

        <button
          type="submit"
          disabled={!canSubmit}
          className="rounded-md bg-indigo-600 px-5 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
        >
          {submitting ? 'Analysing…' : 'Analyse match'}
        </button>
      </form>
    </div>
  )
}
