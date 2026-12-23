import { AxiosError, AxiosHeaders } from 'axios'
import { describe, expect, it } from 'vitest'
import { stubSystemTheme } from '../test/setup'
import { EMPTY_INPUT, STATUSES, safeHttpUrl } from './applications'
import { getErrorMessage } from './errors'
import { formatPercent, formatRelative } from './format'
import { buildSegments } from './highlight'
import { cleanContent } from './optimizer'
import { scoreBand, scoreColor } from './score'
import { applyTheme, currentTheme, resolveTheme, setTheme } from './theme'
import type { HighlightSpan, OptimizedContent } from './types'

function axiosError(status: number | null, data: unknown = {}): AxiosError {
  const error = new AxiosError('failed')
  if (status !== null) {
    error.response = { status, data, statusText: '', headers: {}, config: { headers: new AxiosHeaders() } }
  }
  return error
}

describe('safeHttpUrl', () => {
  it.each([
    ['https://example.com/jobs/1?x=1', 'https://example.com/jobs/1?x=1'],
    ['http://example.com', 'http://example.com/'],
  ])('accepts %s', (input, expected) => {
    expect(safeHttpUrl(input)).toBe(expected)
  })

  it.each([
    'javascript:alert(1)',
    'JAVASCRIPT:alert(1)',
    'data:text/html,<script>alert(1)</script>',
    'ftp://example.com',
    'file:///etc/passwd',
    'example.com',
    '//example.com',
    '',
    null,
  ])('refuses %s', (input) => {
    expect(safeHttpUrl(input)).toBeNull()
  })
})

describe('getErrorMessage', () => {
  it('uses a string detail from the API', () => {
    expect(getErrorMessage(axiosError(409, { detail: 'A user with this email already exists' }))).toBe(
      'A user with this email already exists',
    )
  })

  it('joins validation messages', () => {
    const detail = [{ msg: 'String should have at least 8 characters' }, { msg: 'Value error' }, {}]
    expect(getErrorMessage(axiosError(422, { detail }))).toBe(
      'String should have at least 8 characters; Value error; Invalid input',
    )
  })

  it('explains when the server cannot be reached', () => {
    expect(getErrorMessage(axiosError(null))).toMatch(/Cannot reach the server/)
  })

  it('falls back for anything else', () => {
    expect(getErrorMessage(axiosError(500, 'oops'), 'Custom fallback')).toBe('Custom fallback')
    expect(getErrorMessage(new Error('boom'))).toBe('Something went wrong. Please try again.')
    expect(getErrorMessage('a string')).toBe('Something went wrong. Please try again.')
  })
})

describe('score helpers', () => {
  it.each([
    [100, '#15803d', 'Strong overlap'],
    [70, '#15803d', 'Strong overlap'],
    [69.9, '#b45309', 'Partial overlap'],
    [45, '#b45309', 'Partial overlap'],
    [44.9, '#dc2626', 'Limited overlap'],
    [0, '#dc2626', 'Limited overlap'],
  ])('score %s -> colour %s, band %s', (score, colour, band) => {
    expect(scoreColor(score)).toBe(colour)
    expect(scoreBand(score)).toBe(band)
  })
})

describe('formatting', () => {
  it('rounds percentages', () => {
    expect(formatPercent(0.4)).toBe('40%')
    expect(formatPercent(0.666)).toBe('67%')
    expect(formatPercent(1)).toBe('100%')
  })

  it('describes times relative to now', () => {
    const now = new Date('2026-12-23T12:00:00Z').getTime()
    expect(formatRelative('2026-12-23T12:00:00Z', now)).toMatch(/now/)
    expect(formatRelative('2026-12-23T11:00:00Z', now)).toMatch(/1 hour ago/)
    expect(formatRelative('2026-12-21T12:00:00Z', now)).toMatch(/2 days ago/)
    expect(formatRelative('2026-12-23T11:58:00Z', now)).toMatch(/2 minutes ago/)
  })
})

describe('buildSegments', () => {
  const span = (start: number, end: number, skill: string, status: HighlightSpan['status'] = 'matched'): HighlightSpan => ({
    start,
    end,
    skill,
    status,
  })

  it('splits text around highlighted skills', () => {
    expect(buildSegments('We use Python and Docker daily', [span(7, 13, 'Python'), span(18, 24, 'Docker', 'missing')])).toEqual([
      { text: 'We use ' },
      { text: 'Python', status: 'matched' },
      { text: ' and ' },
      { text: 'Docker', status: 'missing' },
      { text: ' daily' },
    ])
  })

  it('treats offsets as code points so emoji do not shift the highlights', () => {
    const text = '\u{1F680}\u{1F680} Python'
    expect(text.length).toBe(11) // UTF-16 units
    expect(Array.from(text)).toHaveLength(9) // code points, which is what the API counts
    expect(buildSegments(text, [span(3, 9, 'Python')])).toEqual([
      { text: '\u{1F680}\u{1F680} ' },
      { text: 'Python', status: 'matched' },
    ])
  })

  it('ignores overlapping or out-of-range spans instead of failing', () => {
    expect(buildSegments('abcdef', [span(0, 3, 'a'), span(2, 4, 'b'), span(4, 99, 'c')])).toEqual([
      { text: 'abc', status: 'matched' },
      { text: 'def' },
    ])
    expect(buildSegments('', [])).toEqual([])
    expect(buildSegments('plain', [])).toEqual([{ text: 'plain' }])
  })
})

describe('cleanContent', () => {
  const base: OptimizedContent = {
    header: { name: 'A', email: null, phone: null, links: [] },
    summary: '',
    summary_new_terms: [],
    skills: [' Python ', '', '   '],
    experience: [
      {
        title: 'Dev',
        organization: '',
        dates: '',
        bullets: [
          { text: 'Built it', original: null, status: 'edited', new_terms: [] },
          { text: '   ', original: null, status: 'edited', new_terms: [] },
        ],
      },
    ],
    projects: [{ name: 'P', technologies: '', bullets: [{ text: '', original: null, status: 'edited', new_terms: [] }] }],
    education: [],
    certifications: ['', ' Cert '],
  }

  it('drops blank rows and trims, so unfinished edits cannot fail server validation', () => {
    const cleaned = cleanContent(base)
    expect(cleaned.skills).toEqual(['Python'])
    expect(cleaned.certifications).toEqual(['Cert'])
    expect(cleaned.experience[0].bullets.map((b) => b.text)).toEqual(['Built it'])
    expect(cleaned.projects[0].bullets).toEqual([])
  })

  it('does not change the original object', () => {
    cleanContent(base)
    expect(base.skills).toHaveLength(3)
  })
})

describe('application statuses', () => {
  it('lists the five pipeline stages in order', () => {
    expect(STATUSES.map((s) => s.key)).toEqual(['saved', 'applied', 'interview', 'offer', 'rejected'])
  })

  it('starts new applications as saved with no link or date', () => {
    expect(EMPTY_INPUT).toMatchObject({ status: 'saved', job_url: null, applied_on: null, analysis_id: null })
  })
})

describe('theme', () => {
  it('follows the system preference when nothing is saved', () => {
    stubSystemTheme(true)
    expect(resolveTheme()).toBe('dark')
    stubSystemTheme(false)
    expect(resolveTheme()).toBe('light')
  })

  it('prefers the saved choice over the system', () => {
    stubSystemTheme(true)
    localStorage.setItem('careerlens_theme', 'light')
    expect(resolveTheme()).toBe('light')
  })

  it('ignores a corrupted saved value', () => {
    stubSystemTheme(false)
    localStorage.setItem('careerlens_theme', 'purple')
    expect(resolveTheme()).toBe('light')
  })

  it('applies, saves and announces a change', () => {
    let notified = 0
    window.addEventListener('careerlens:theme', () => (notified += 1))
    setTheme('dark')
    expect(currentTheme()).toBe('dark')
    expect(localStorage.getItem('careerlens_theme')).toBe('dark')
    expect(notified).toBe(1)
    applyTheme('light')
    expect(currentTheme()).toBe('light')
  })
})
