import { useState } from 'react'
import type { FormEvent } from 'react'
import { useFetch } from '../../hooks/useFetch'
import { api } from '../../lib/api'
import { STATUSES } from '../../lib/applications'
import { getErrorMessage } from '../../lib/errors'
import { formatDate } from '../../lib/format'
import type { AnalysisSummary, Application, ApplicationInput } from '../../lib/types'
import Alert from '../Alert'

const inputClass = 'w-full rounded-md border border-slate-300 px-3 py-2 text-sm'

export default function ApplicationForm({
  existing,
  initial,
  onSaved,
  onCancel,
}: {
  existing: Application | null
  initial: ApplicationInput
  onSaved: (application: Application) => void
  onCancel: () => void
}) {
  const analyses = useFetch<AnalysisSummary[]>('/analyses')
  const [values, setValues] = useState<ApplicationInput>(initial)
  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)

  const set = <K extends keyof ApplicationInput>(key: K, value: ApplicationInput[K]) =>
    setValues((current) => ({ ...current, [key]: value }))

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault()
    setError(null)
    setSaving(true)
    const payload = {
      ...values,
      company: values.company.trim(),
      role_title: values.role_title.trim(),
      job_url: values.job_url?.trim() || null,
    }
    try {
      const response = existing
        ? await api.patch<Application>(`/applications/${existing.id}`, payload)
        : await api.post<Application>('/applications', payload)
      onSaved(response.data)
    } catch (err) {
      setError(getErrorMessage(err, 'Could not save the application.'))
    } finally {
      setSaving(false)
    }
  }

  return (
    <form
      onSubmit={handleSubmit}
      aria-label={existing ? 'Edit application' : 'New application'}
      className="space-y-4 rounded-xl border border-indigo-200 bg-white p-5"
    >
      <h2 className="text-sm font-semibold text-slate-800">
        {existing ? 'Edit application' : 'New application'}
      </h2>
      {error && <Alert>{error}</Alert>}

      <div className="grid gap-4 sm:grid-cols-2">
        <label className="block space-y-1 text-sm">
          <span className="font-medium text-slate-700">Company</span>
          <input
            type="text"
            required
            maxLength={150}
            value={values.company}
            onChange={(event) => set('company', event.target.value)}
            className={inputClass}
          />
        </label>
        <label className="block space-y-1 text-sm">
          <span className="font-medium text-slate-700">Role</span>
          <input
            type="text"
            required
            maxLength={150}
            value={values.role_title}
            onChange={(event) => set('role_title', event.target.value)}
            className={inputClass}
          />
        </label>
        <label className="block space-y-1 text-sm">
          <span className="font-medium text-slate-700">Status</span>
          <select
            value={values.status}
            onChange={(event) => set('status', event.target.value as ApplicationInput['status'])}
            className={inputClass}
          >
            {STATUSES.map((status) => (
              <option key={status.key} value={status.key}>
                {status.label}
              </option>
            ))}
          </select>
        </label>
        <label className="block space-y-1 text-sm">
          <span className="font-medium text-slate-700">Date applied</span>
          <input
            type="date"
            value={values.applied_on ?? ''}
            onChange={(event) => set('applied_on', event.target.value || null)}
            className={inputClass}
          />
        </label>
        <label className="block space-y-1 text-sm sm:col-span-2">
          <span className="font-medium text-slate-700">
            Job posting link <span className="text-slate-500">(optional, http or https)</span>
          </span>
          <input
            type="url"
            maxLength={500}
            value={values.job_url ?? ''}
            onChange={(event) => set('job_url', event.target.value || null)}
            placeholder="https://"
            className={inputClass}
          />
        </label>
        <label className="block space-y-1 text-sm sm:col-span-2">
          <span className="font-medium text-slate-700">
            Linked analysis <span className="text-slate-500">(optional)</span>
          </span>
          <select
            value={values.analysis_id ?? ''}
            onChange={(event) => set('analysis_id', event.target.value || null)}
            className={inputClass}
          >
            <option value="">None</option>
            {analyses.data?.map((analysis) => (
              <option key={analysis.id} value={analysis.id}>
                {analysis.job_title || 'Untitled role'} · {analysis.overall_score.toFixed(1)} ·{' '}
                {formatDate(analysis.created_at)}
              </option>
            ))}
          </select>
        </label>
        <label className="block space-y-1 text-sm sm:col-span-2">
          <span className="font-medium text-slate-700">Notes</span>
          <textarea
            rows={4}
            maxLength={5000}
            value={values.notes}
            onChange={(event) => set('notes', event.target.value)}
            placeholder="Contacts, interview dates, questions to prepare…"
            className={inputClass}
          />
        </label>
      </div>

      <div className="flex gap-2">
        <button
          type="submit"
          disabled={saving}
          className="rounded-md bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-60"
        >
          {saving ? 'Saving…' : existing ? 'Save changes' : 'Add application'}
        </button>
        <button
          type="button"
          onClick={onCancel}
          className="rounded-md border border-slate-300 px-4 py-2 text-sm text-slate-700 hover:bg-slate-100"
        >
          Cancel
        </button>
      </div>
    </form>
  )
}
