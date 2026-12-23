import { useRef, useState } from 'react'
import type { ChangeEvent, FormEvent } from 'react'
import { Link } from 'react-router-dom'
import Alert from '../components/Alert'
import SkillChips from '../components/SkillChips'
import Spinner from '../components/Spinner'
import { useFetch } from '../hooks/useFetch'
import { api } from '../lib/api'
import { getErrorMessage } from '../lib/errors'
import { formatDate } from '../lib/format'
import type { Resume } from '../lib/types'

const MAX_UPLOAD_BYTES = 5 * 1024 * 1024

export default function ResumesPage() {
  const { data: resumes, error, loading, reload } = useFetch<Resume[]>('/resumes')
  const fileInput = useRef<HTMLInputElement>(null)
  const [file, setFile] = useState<File | null>(null)
  const [uploadError, setUploadError] = useState<string | null>(null)
  const [uploading, setUploading] = useState(false)
  const [expanded, setExpanded] = useState<string | null>(null)

  const handleFileChange = (event: ChangeEvent<HTMLInputElement>) => {
    const selected = event.target.files?.[0] ?? null
    setUploadError(null)
    if (selected && selected.size > MAX_UPLOAD_BYTES) {
      setUploadError('File is larger than 5 MB.')
      setFile(null)
      return
    }
    setFile(selected)
  }

  const handleUpload = async (event: FormEvent) => {
    event.preventDefault()
    if (!file) return
    setUploadError(null)
    setUploading(true)
    try {
      const body = new FormData()
      body.append('file', file)
      await api.post('/resumes/upload', body)
      setFile(null)
      if (fileInput.current) fileInput.current.value = ''
      reload()
    } catch (err) {
      setUploadError(getErrorMessage(err, 'Upload failed.'))
    } finally {
      setUploading(false)
    }
  }

  const handleDelete = async (resume: Resume) => {
    if (!window.confirm(`Delete "${resume.original_filename}" and its analyses?`)) return
    try {
      await api.delete(`/resumes/${resume.id}`)
      reload()
    } catch (err) {
      setUploadError(getErrorMessage(err, 'Delete failed.'))
    }
  }

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">Resumes</h1>
        <p className="text-sm text-slate-500">
          Upload a PDF (up to 5 MB). Text-based PDFs only; scanned images are not supported.
        </p>
      </div>

      <form
        onSubmit={handleUpload}
        className="space-y-3 rounded-xl border border-slate-200 bg-white p-5"
      >
        {uploadError && <Alert>{uploadError}</Alert>}
        <div className="flex flex-wrap items-center gap-3">
          <label htmlFor="resume-file" className="sr-only">
            Resume PDF
          </label>
          <input
            id="resume-file"
            ref={fileInput}
            type="file"
            accept="application/pdf"
            onChange={handleFileChange}
            className="text-sm text-slate-600 file:mr-3 file:rounded-md file:border-0 file:bg-slate-100 file:px-3 file:py-2 file:text-sm file:font-medium hover:file:bg-slate-200"
          />
          <button
            type="submit"
            disabled={!file || uploading}
            className="rounded-md bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            {uploading ? 'Analysing PDF…' : 'Upload'}
          </button>
        </div>
      </form>

      {loading && <Spinner label="Loading resumes" />}
      {error && <Alert>{error}</Alert>}

      {resumes && resumes.length === 0 && (
        <p className="text-sm text-slate-500">No resumes yet. Upload one above.</p>
      )}

      <ul className="space-y-4">
        {resumes?.map((resume) => {
          const isOpen = expanded === resume.id
          const { parsed_data: parsed } = resume
          return (
            <li
              key={resume.id}
              className="space-y-3 rounded-xl border border-slate-200 bg-white p-5"
            >
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <p className="font-medium text-slate-900">{resume.original_filename}</p>
                  <p className="text-xs text-slate-500">
                    Uploaded {formatDate(resume.created_at)} · {parsed.skill_count} skills detected
                  </p>
                </div>
                <div className="flex gap-2 text-sm">
                  <Link
                    to={`/resumes/${resume.id}/report`}
                    className="rounded-md border border-slate-300 px-3 py-1.5 text-slate-700 hover:bg-slate-100"
                  >
                    Quality check
                  </Link>
                  <Link
                    to={`/analyses/new?resume=${resume.id}`}
                    className="rounded-md bg-indigo-50 px-3 py-1.5 font-medium text-indigo-700 hover:bg-indigo-100"
                  >
                    Analyse
                  </Link>
                  <button
                    type="button"
                    onClick={() => setExpanded(isOpen ? null : resume.id)}
                    className="rounded-md border border-slate-300 px-3 py-1.5 text-slate-700 hover:bg-slate-100"
                  >
                    {isOpen ? 'Hide' : 'Details'}
                  </button>
                  <button
                    type="button"
                    onClick={() => handleDelete(resume)}
                    className="rounded-md border border-red-200 px-3 py-1.5 text-red-700 hover:bg-red-50"
                  >
                    Delete
                  </button>
                </div>
              </div>

              {isOpen && (
                <div className="space-y-3 border-t border-slate-100 pt-3 text-sm">
                  <dl className="grid gap-2 sm:grid-cols-2">
                    <div>
                      <dt className="text-xs text-slate-500">Name</dt>
                      <dd>{parsed.candidate_name ?? 'Not detected'}</dd>
                    </div>
                    <div>
                      <dt className="text-xs text-slate-500">Years of experience stated</dt>
                      <dd>{parsed.years_of_experience ?? 'Not stated'}</dd>
                    </div>
                    <div>
                      <dt className="text-xs text-slate-500">Email</dt>
                      <dd>{parsed.emails.join(', ') || 'Not detected'}</dd>
                    </div>
                    <div>
                      <dt className="text-xs text-slate-500">Phone</dt>
                      <dd>{parsed.phones.join(', ') || 'Not detected'}</dd>
                    </div>
                  </dl>
                  <SkillChips skills={parsed.skills} emptyText="No known skills detected." />
                </div>
              )}
            </li>
          )
        })}
      </ul>
    </div>
  )
}
