import type { HighlightSpan } from './types'

export interface Segment {
  text: string
  status?: HighlightSpan['status']
}

// The API reports offsets in Unicode code points (Python), not UTF-16 units
// (JavaScript), so the text is split by code point before slicing.
export function buildSegments(text: string, spans: HighlightSpan[]): Segment[] {
  const chars = Array.from(text)
  const segments: Segment[] = []
  let cursor = 0

  for (const span of spans) {
    if (span.start < cursor || span.end > chars.length) continue
    if (span.start > cursor) segments.push({ text: chars.slice(cursor, span.start).join('') })
    segments.push({ text: chars.slice(span.start, span.end).join(''), status: span.status })
    cursor = span.end
  }
  if (cursor < chars.length) segments.push({ text: chars.slice(cursor).join('') })
  return segments
}
