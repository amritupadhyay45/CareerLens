import { useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import Alert from '../components/Alert'
import ApplicationCard from '../components/applications/ApplicationCard'
import ApplicationForm from '../components/applications/ApplicationForm'
import Spinner from '../components/Spinner'
import { useFetch } from '../hooks/useFetch'
import { api } from '../lib/api'
import { EMPTY_INPUT, STATUSES } from '../lib/applications'
import { getErrorMessage } from '../lib/errors'
import type { Application, ApplicationInput, ApplicationStatus } from '../lib/types'

interface FormState {
  existing: Application | null
  initial: ApplicationInput
}

function toInput(application: Application): ApplicationInput {
  return {
    company: application.company,
    role_title: application.role_title,
    status: application.status,
    job_url: application.job_url,
    notes: application.notes,
    applied_on: application.applied_on,
    analysis_id: application.analysis_id,
  }
}

export default function ApplicationsPage() {
  const { data, error, loading, setData } = useFetch<Application[]>('/applications')
  const [searchParams, setSearchParams] = useSearchParams()
  const [form, setForm] = useState<FormState | null>(() =>
    searchParams.get('new')
      ? {
          existing: null,
          initial: {
            ...EMPTY_INPUT,
            role_title: searchParams.get('role') ?? '',
            analysis_id: searchParams.get('analysis'),
          },
        }
      : null,
  )
  const [query, setQuery] = useState('')
  const [busyId, setBusyId] = useState<string | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)

  // The query string only seeds the form once; drop it so a refresh does not reopen it.
  const seeded = searchParams.has('new')
  useEffect(() => {
    if (seeded) setSearchParams({}, { replace: true })
  }, [seeded, setSearchParams])

  const applications = useMemo(() => data ?? [], [data])
  const visible = useMemo(() => {
    const needle = query.trim().toLowerCase()
    return needle === ''
      ? applications
      : applications.filter(
          (item) =>
            item.company.toLowerCase().includes(needle) || item.role_title.toLowerCase().includes(needle),
        )
  }, [applications, query])

  const replace = (updated: Application) =>
    setData(applications.map((item) => (item.id === updated.id ? updated : item)))

  const handleSaved = (saved: Application) => {
    setData(
      form?.existing
        ? applications.map((item) => (item.id === saved.id ? saved : item))
        : [saved, ...applications],
    )
    setForm(null)
  }

  const changeStatus = async (application: Application, status: ApplicationStatus) => {
    if (status === application.status) return
    setActionError(null)
    setBusyId(application.id)
    try {
      const response = await api.patch<Application>(`/applications/${application.id}`, { status })
      replace(response.data)
    } catch (err) {
      setActionError(getErrorMessage(err, 'Could not change the status.'))
    } finally {
      setBusyId(null)
    }
  }

  const remove = async (application: Application) => {
    if (!window.confirm(`Delete the application to ${application.company}?`)) return
    setActionError(null)
    try {
      await api.delete(`/applications/${application.id}`)
      setData(applications.filter((item) => item.id !== application.id))
    } catch (err) {
      setActionError(getErrorMessage(err, 'Could not delete the application.'))
    }
  }

  if (loading && !data) return <Spinner label="Loading applications" />
  if (error) return <Alert>{error}</Alert>

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold text-slate-900">Applications</h1>
          <p className="text-sm text-slate-500">Track where each application stands.</p>
        </div>
        <div className="flex gap-2">
          <input
            type="search"
            aria-label="Search applications"
            placeholder="Search company or role"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            className="w-52 rounded-md border border-slate-300 px-3 py-2 text-sm"
          />
          <button
            type="button"
            onClick={() => setForm({ existing: null, initial: EMPTY_INPUT })}
            className="rounded-md bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700"
          >
            Add application
          </button>
        </div>
      </div>

      {actionError && <Alert>{actionError}</Alert>}

      {form && (
        <ApplicationForm
          key={form.existing?.id ?? 'new'}
          existing={form.existing}
          initial={form.initial}
          onSaved={handleSaved}
          onCancel={() => setForm(null)}
        />
      )}

      {applications.length === 0 && !form ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center">
          <p className="text-slate-700">No applications yet.</p>
          <p className="mt-1 text-sm text-slate-500">
            Add one here, or use “Track application” on an analysis to link its match score.
          </p>
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-5">
          {STATUSES.map((status) => {
            const items = visible.filter((item) => item.status === status.key)
            return (
              <section key={status.key} aria-label={`${status.label} applications`} className="min-w-0 space-y-3">
                <div className="flex items-center justify-between">
                  <h2
                    title={status.hint}
                    className={`rounded-full px-3 py-1 text-xs font-semibold ring-1 ring-inset ${status.badge}`}
                  >
                    {status.label}
                  </h2>
                  <span className="text-xs text-slate-500">{items.length}</span>
                </div>
                {items.length === 0 ? (
                  <p className="rounded-lg border border-dashed border-slate-200 p-3 text-center text-xs text-slate-500">
                    Nothing here
                  </p>
                ) : (
                  items.map((application) => (
                    <ApplicationCard
                      key={application.id}
                      application={application}
                      busy={busyId === application.id}
                      onStatusChange={(next) => void changeStatus(application, next)}
                      onEdit={() => setForm({ existing: application, initial: toInput(application) })}
                      onDelete={() => void remove(application)}
                    />
                  ))
                )}
              </section>
            )
          })}
        </div>
      )}
    </div>
  )
}
