import { buildSegments } from '../../lib/highlight'
import type { HighlightSpan } from '../../lib/types'

export default function HighlightedJob({
  text,
  spans,
}: {
  text: string
  spans: HighlightSpan[]
}) {
  return (
    <div className="space-y-3">
      <p className="flex flex-wrap gap-4 text-xs text-slate-600">
        <span>
          <mark className="rounded bg-green-50 px-1.5 py-0.5 text-green-800 ring-1 ring-inset ring-green-200">
            Skill
          </mark>{' '}
          on your resume
        </span>
        <span>
          <mark className="rounded bg-red-50 px-1.5 py-0.5 text-red-800 ring-1 ring-inset ring-red-200">
            Skill
          </mark>{' '}
          missing from your resume
        </span>
      </p>
      <div className="max-h-96 overflow-y-auto whitespace-pre-wrap rounded-lg bg-slate-50 p-4 text-sm leading-relaxed text-slate-700">
        {buildSegments(text, spans).map((segment, index) =>
          segment.status ? (
            <mark
              key={index}
              className={`rounded px-1 py-0.5 ring-1 ring-inset ${
                segment.status === 'matched'
                  ? 'bg-green-50 text-green-800 ring-green-200'
                  : 'bg-red-50 text-red-800 ring-red-200'
              }`}
            >
              {segment.text}
            </mark>
          ) : (
            <span key={index}>{segment.text}</span>
          ),
        )}
      </div>
    </div>
  )
}
