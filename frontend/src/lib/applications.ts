import type { ApplicationInput, ApplicationStatus } from './types'

export const STATUSES: {
  key: ApplicationStatus
  label: string
  badge: string
  hint: string
}[] = [
  { key: 'saved', label: 'Saved', badge: 'bg-slate-100 text-slate-700 ring-slate-200', hint: 'Interested, not applied yet' },
  { key: 'applied', label: 'Applied', badge: 'bg-sky-50 text-sky-800 ring-sky-200', hint: 'Application sent' },
  { key: 'interview', label: 'Interview', badge: 'bg-indigo-50 text-indigo-700 ring-indigo-200', hint: 'In the interview process' },
  { key: 'offer', label: 'Offer', badge: 'bg-green-50 text-green-800 ring-green-200', hint: 'Received an offer' },
  { key: 'rejected', label: 'Rejected', badge: 'bg-red-50 text-red-800 ring-red-200', hint: 'Not moving forward' },
]

export const STATUS_BY_KEY = Object.fromEntries(STATUSES.map((status) => [status.key, status])) as Record<
  ApplicationStatus,
  (typeof STATUSES)[number]
>

/** Job links come from the server already validated, but guard the href anyway. */
export function safeHttpUrl(value: string | null): string | null {
  if (!value) return null
  try {
    const url = new URL(value)
    return url.protocol === 'http:' || url.protocol === 'https:' ? url.href : null
  } catch {
    return null
  }
}

export const EMPTY_INPUT: ApplicationInput = {
  company: '',
  role_title: '',
  status: 'saved',
  job_url: null,
  notes: '',
  applied_on: null,
  analysis_id: null,
}
