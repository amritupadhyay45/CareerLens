import { isAxiosError } from 'axios'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import Alert from '../components/Alert'
import PdfPreview from '../components/optimizer/PdfPreview'
import ResumeEditor from '../components/optimizer/ResumeEditor'
import TemplatePicker from '../components/optimizer/TemplatePicker'
import Spinner from '../components/Spinner'
import { api } from '../lib/api'
import { getErrorMessage } from '../lib/errors'
import { cleanContent, downloadBlob, renderPdf } from '../lib/optimizer'
import type { OptimizedContent, OptimizedResume, TemplateName } from '../lib/types'

const PREVIEW_DELAY_MS = 600

type Phase = 'loading' | 'missing' | 'ready' | 'error'

function fileName(content: OptimizedContent): string {
  const name = (content.header.name ?? 'resume').trim().replace(/[^A-Za-z0-9]+/g, '-')
  return `${name || 'resume'}-optimized.pdf`
}

export default function OptimizePage() {
  const { id = '' } = useParams()
  const [phase, setPhase] = useState<Phase>('loading')
  const [loadError, setLoadError] = useState<string | null>(null)
  const [saved, setSaved] = useState<OptimizedResume | null>(null)
  const [content, setContent] = useState<OptimizedContent | null>(null)
  const [template, setTemplate] = useState<TemplateName>('classic')
  const [busy, setBusy] = useState<'generate' | 'save' | 'download' | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [preview, setPreview] = useState<{ url: string | null; loading: boolean; error: string | null }>({
    url: null,
    loading: false,
    error: null,
  })
  const previewUrl = useRef<string | null>(null)

  const adopt = useCallback((data: OptimizedResume) => {
    setSaved(data)
    setContent(data.content)
    setTemplate(data.template)
    setPhase('ready')
  }, [])

  useEffect(() => {
    let active = true
    api
      .get<OptimizedResume>(`/analyses/${id}/optimized`)
      .then((response) => {
        if (active) adopt(response.data)
      })
      .catch((error: unknown) => {
        if (!active) return
        if (isAxiosError(error) && error.response?.status === 404 && error.response.data?.detail === 'No optimized resume yet') {
          setPhase('missing')
        } else {
          setLoadError(getErrorMessage(error))
          setPhase('error')
        }
      })
    return () => {
      active = false
    }
  }, [id, adopt])

  const cleaned = useMemo(() => (content ? cleanContent(content) : null), [content])
  const dirty =
    saved !== null &&
    cleaned !== null &&
    (template !== saved.template || JSON.stringify(cleaned) !== JSON.stringify(saved.content))

  useEffect(() => {
    if (!cleaned) return
    let cancelled = false
    const timer = window.setTimeout(async () => {
      setPreview((current) => ({ ...current, loading: true }))
      try {
        const blob = await renderPdf(id, cleaned, template)
        if (cancelled) return
        const url = URL.createObjectURL(blob)
        if (previewUrl.current) URL.revokeObjectURL(previewUrl.current)
        previewUrl.current = url
        setPreview({ url, loading: false, error: null })
      } catch (error) {
        if (!cancelled) {
          setPreview((current) => ({ ...current, loading: false, error: getErrorMessage(error, 'Could not build the preview.') }))
        }
      }
    }, PREVIEW_DELAY_MS)
    return () => {
      cancelled = true
      window.clearTimeout(timer)
    }
  }, [cleaned, template, id])

  useEffect(
    () => () => {
      if (previewUrl.current) URL.revokeObjectURL(previewUrl.current)
    },
    [],
  )

  const generate = async () => {
    if ((saved?.edited || dirty) && !window.confirm('Regenerating replaces your edits. Continue?')) return
    setActionError(null)
    setNotice(null)
    setBusy('generate')
    try {
      const response = await api.post<OptimizedResume>(`/analyses/${id}/optimized`)
      adopt(response.data)
    } catch (error) {
      setActionError(getErrorMessage(error, 'Could not generate the resume.'))
    } finally {
      setBusy(null)
    }
  }

  const save = async () => {
    if (!cleaned) return
    setActionError(null)
    setBusy('save')
    try {
      const response = await api.put<OptimizedResume>(`/analyses/${id}/optimized`, { content: cleaned, template })
      adopt(response.data)
      setNotice('Saved.')
    } catch (error) {
      setActionError(getErrorMessage(error, 'Could not save your changes.'))
    } finally {
      setBusy(null)
    }
  }

  const download = async () => {
    if (!cleaned) return
    setActionError(null)
    setBusy('download')
    try {
      downloadBlob(await renderPdf(id, cleaned, template), fileName(cleaned))
    } catch (error) {
      setActionError(getErrorMessage(error, 'Could not build the PDF.'))
    } finally {
      setBusy(null)
    }
  }

  const discard = async () => {
    if (!window.confirm('Delete the optimized resume for this analysis?')) return
    try {
      await api.delete(`/analyses/${id}/optimized`)
      setSaved(null)
      setContent(null)
      setPreview({ url: null, loading: false, error: null })
      setPhase('missing')
    } catch (error) {
      setActionError(getErrorMessage(error, 'Could not delete it.'))
    }
  }

  const back = (
    <Link to={`/analyses/${id}`} className="text-sm text-indigo-600 hover:underline">
      ← Back to analysis
    </Link>
  )

  if (phase === 'loading') return <Spinner label="Loading" />
  if (phase === 'error') return <Alert>{loadError}</Alert>

  if (phase === 'missing') {
    return (
      <div className="space-y-6">
        <div>
          {back}
          <h1 className="mt-1 text-2xl font-semibold text-slate-900">Optimize your resume</h1>
        </div>
        {actionError && <Alert>{actionError}</Alert>}
        <section className="space-y-4 rounded-xl border border-slate-200 bg-white p-6">
          <p className="text-sm text-slate-700">
            Gemini rewrites your resume for this job. It may only reuse facts that are already in
            your resume, and the server checks that before showing you anything:
          </p>
          <ul className="list-disc space-y-1 pl-5 text-sm text-slate-600">
            <li>Every rewritten bullet must trace back to one of your original bullets.</li>
            <li>Numbers, skills and years of experience that are not in your resume are rejected.</li>
            <li>Employers, titles, dates and schools must match your resume exactly.</li>
            <li>New wording and stronger role verbs are flagged for you to check.</li>
          </ul>
          <button
            type="button"
            onClick={generate}
            disabled={busy === 'generate'}
            className="rounded-md bg-indigo-600 px-5 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-60"
          >
            {busy === 'generate' ? 'Generating (about 10 seconds)…' : 'Generate optimized resume'}
          </button>
        </section>
      </div>
    )
  }

  if (!saved || !content) return null

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          {back}
          <h1 className="mt-1 text-2xl font-semibold text-slate-900">Optimized resume</h1>
          <p className="text-sm text-slate-500">
            {saved.edited ? 'Contains your edits.' : 'Fresh from the AI.'}
            {dirty ? ' You have unsaved changes.' : ''}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={save}
            disabled={!dirty || busy !== null}
            className="rounded-md border border-slate-300 px-4 py-2 text-sm text-slate-700 hover:bg-slate-100 disabled:opacity-50"
          >
            {busy === 'save' ? 'Saving…' : 'Save changes'}
          </button>
          <button
            type="button"
            onClick={download}
            disabled={busy !== null}
            className="rounded-md bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-60"
          >
            {busy === 'download' ? 'Preparing…' : 'Download PDF'}
          </button>
          <button
            type="button"
            onClick={generate}
            disabled={busy !== null}
            className="rounded-md border border-slate-300 px-4 py-2 text-sm text-slate-700 hover:bg-slate-100 disabled:opacity-50"
          >
            {busy === 'generate' ? 'Generating…' : 'Regenerate'}
          </button>
          <button
            type="button"
            onClick={discard}
            className="rounded-md border border-red-200 px-4 py-2 text-sm text-red-700 hover:bg-red-50"
          >
            Delete
          </button>
        </div>
      </div>

      {actionError && <Alert>{actionError}</Alert>}
      {notice && <Alert kind="info">{notice}</Alert>}

      <section aria-label="Verification" className="space-y-2 rounded-xl border border-indigo-200 bg-indigo-50 p-4">
        <h2 className="text-sm font-semibold text-indigo-700">What we checked against your resume</h2>
        <ul className="list-disc space-y-1 pl-5 text-sm text-slate-700">
          {saved.report.notes.map((note) => (
            <li key={note}>{note}</li>
          ))}
        </ul>
        <p className="text-xs text-slate-600">
          These checks cannot judge whether a rewrite overstates your role in other ways, so read
          every line before sending it.
        </p>
      </section>

      <TemplatePicker value={template} onChange={setTemplate} />

      <div className="grid gap-6 xl:grid-cols-2">
        <section className="min-w-0 rounded-xl border border-slate-200 bg-white p-5">
          <ResumeEditor content={content} onChange={setContent} />
        </section>
        <section className="min-w-0">
          <PdfPreview url={preview.url} loading={preview.loading} error={preview.error} />
        </section>
      </div>
    </div>
  )
}
