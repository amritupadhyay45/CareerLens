export default function PdfPreview({
  url,
  loading,
  error,
}: {
  url: string | null
  loading: boolean
  error: string | null
}) {
  return (
    <div className="space-y-2">
      <div className="relative h-[780px] overflow-hidden rounded-lg border border-slate-200 bg-slate-100">
        {url ? (
          <iframe
            title="Resume preview"
            src={`${url}#toolbar=0&navpanes=0`}
            className="h-full w-full bg-white"
          />
        ) : (
          <p className="flex h-full items-center justify-center text-sm text-slate-500">
            {error ? 'Preview unavailable' : 'Preparing preview…'}
          </p>
        )}
        {loading && url && (
          <span
            role="status"
            className="absolute right-3 top-3 rounded-full bg-slate-900/80 px-3 py-1 text-xs text-white"
          >
            Updating…
          </span>
        )}
      </div>
      {error && <p role="alert" className="text-xs text-red-600">{error}</p>}
      <p className="text-xs text-slate-500">
        This is the exact PDF you will download. If your browser cannot show it here, use Download PDF.
      </p>
    </div>
  )
}
