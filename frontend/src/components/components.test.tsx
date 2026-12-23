import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import { AuthContext } from '../lib/auth-context'
import type { AuthContextValue } from '../lib/auth-context'
import { stubSystemTheme } from '../test/setup'
import type { Application, Scoring } from '../lib/types'
import ApplicationCard from './applications/ApplicationCard'
import ScoreBreakdown from './analysis/ScoreBreakdown'
import FormattedText from './FormattedText'
import ProtectedRoute from './ProtectedRoute'
import SkillChips from './SkillChips'
import ThemeToggle from './ThemeToggle'

describe('FormattedText (model output is never injected as HTML)', () => {
  it('renders bullets and bold', () => {
    const { container } = render(<FormattedText text={'Intro **key**\n- one\n- two **strong**'} />)
    expect(container.querySelectorAll('li')).toHaveLength(2)
    expect(container.querySelectorAll('strong')).toHaveLength(2)
  })

  it('keeps markup as visible text', () => {
    const hostile = '<img src=x onerror="window.__pwned=1"> <script>window.__pwned=2</script> <b>bold</b>'
    const { container } = render(<FormattedText text={hostile} />)
    expect(container.querySelector('img, script, b')).toBeNull()
    expect(container.textContent).toContain('<script>window.__pwned=2</script>')
    expect((window as unknown as { __pwned?: number }).__pwned).toBeUndefined()
  })

  it('ignores blank lines and unmatched asterisks', () => {
    const { container } = render(<FormattedText text={'a\n\n**not closed\n\n- b'} />)
    expect(container.querySelectorAll('p')).toHaveLength(2)
    expect(container.textContent).toContain('**not closed')
  })
})

describe('SkillChips', () => {
  it('lists skills or shows the empty text', () => {
    const { rerender } = render(<SkillChips skills={['Python', 'Git']} />)
    expect(screen.getAllByRole('listitem').map((li) => li.textContent)).toEqual(['Python', 'Git'])
    rerender(<SkillChips skills={[]} emptyText="Nothing here" />)
    expect(screen.getByText('Nothing here')).toBeInTheDocument()
  })
})

function withAuth(value: Partial<AuthContextValue>, initial = '/private') {
  const context: AuthContextValue = {
    user: null,
    loading: false,
    login: vi.fn(),
    register: vi.fn(),
    logout: vi.fn(),
    ...value,
  }
  return render(
    <AuthContext.Provider value={context}>
      <MemoryRouter initialEntries={[initial]}>
        <Routes>
          <Route path="/login" element={<p>Login page</p>} />
          <Route element={<ProtectedRoute />}>
            <Route path="/private" element={<p>Secret</p>} />
          </Route>
        </Routes>
      </MemoryRouter>
    </AuthContext.Provider>,
  )
}

describe('ProtectedRoute', () => {
  const user = { id: '1', email: 'a@b.co', full_name: null, is_active: true, created_at: '' }

  it('sends visitors without a session to the login page', () => {
    withAuth({ user: null })
    expect(screen.getByText('Login page')).toBeInTheDocument()
    expect(screen.queryByText('Secret')).toBeNull()
  })

  it('shows a loader, not the page, while the session is being checked', () => {
    withAuth({ user: null, loading: true })
    expect(screen.getByRole('status')).toHaveTextContent('Loading your session')
    expect(screen.queryByText('Secret')).toBeNull()
    expect(screen.queryByText('Login page')).toBeNull()
  })

  it('lets a signed-in user through', () => {
    withAuth({ user })
    expect(screen.getByText('Secret')).toBeInTheDocument()
  })
})

describe('ThemeToggle', () => {
  it('switches the page theme and updates its own label', async () => {
    stubSystemTheme(false)
    const events = userEvent.setup()
    render(<ThemeToggle />)

    await events.click(screen.getByRole('button', { name: 'Switch to dark mode' }))
    expect(document.documentElement).toHaveClass('dark')
    expect(localStorage.getItem('careerlens_theme')).toBe('dark')

    await events.click(screen.getByRole('button', { name: 'Switch to light mode' }))
    expect(document.documentElement).not.toHaveClass('dark')
  })
})

const application: Application = {
  id: 'abc',
  company: '<img src=x onerror="window.__pwned=1"> Acme',
  role_title: 'Backend Intern',
  status: 'applied',
  job_url: 'https://example.com/jobs/1',
  notes: 'Recruiter: Priya',
  applied_on: '2026-12-01',
  analysis_id: 'an-1',
  analysis_title: 'Backend Intern',
  analysis_score: 72.4,
  status_changed_at: '',
  created_at: '',
  updated_at: '',
}

function renderCard(overrides: Partial<Application> = {}, handlers = {}) {
  const props = { busy: false, onStatusChange: vi.fn(), onEdit: vi.fn(), onDelete: vi.fn(), ...handlers }
  render(
    <MemoryRouter>
      <ApplicationCard application={{ ...application, ...overrides }} {...props} />
    </MemoryRouter>,
  )
  return props
}

describe('ApplicationCard', () => {
  it('shows company text literally, the score badge and a safe job link', () => {
    renderCard()
    expect(screen.getByRole('heading')).toHaveTextContent('<img src=x onerror="window.__pwned=1"> Acme')
    expect(document.querySelector('img')).toBeNull()
    expect(screen.getByRole('link', { name: 'Match 72' })).toHaveAttribute('href', '/analyses/an-1')

    const link = screen.getByRole('link', { name: /Job posting/ })
    expect(link).toHaveAttribute('href', 'https://example.com/jobs/1')
    expect(link).toHaveAttribute('target', '_blank')
    expect(link).toHaveAttribute('rel', 'noopener noreferrer')
  })

  it('does not render a link at all for an unsafe address', () => {
    renderCard({ job_url: 'javascript:alert(1)' })
    expect(screen.queryByRole('link', { name: /Job posting/ })).toBeNull()
  })

  it('omits the badge when no analysis is linked', () => {
    renderCard({ analysis_id: null, analysis_score: null })
    expect(screen.queryByRole('link', { name: /Match/ })).toBeNull()
  })

  it('reports status changes, edits and deletes', async () => {
    const events = userEvent.setup()
    const handlers = renderCard()

    await events.selectOptions(screen.getByLabelText(/Status for/), 'interview')
    await events.click(screen.getByRole('button', { name: 'Edit' }))
    await events.click(screen.getByRole('button', { name: 'Delete' }))

    expect(handlers.onStatusChange).toHaveBeenCalledWith('interview')
    expect(handlers.onEdit).toHaveBeenCalledOnce()
    expect(handlers.onDelete).toHaveBeenCalledOnce()
  })

  it('disables the status select while a change is saving', () => {
    renderCard({}, { busy: true })
    expect(screen.getByLabelText(/Status for/)).toBeDisabled()
  })
})

const scoring: Scoring = {
  version: 2,
  overall: 55.5,
  potential_overall: 70,
  notes: [],
  components: [
    { key: 'keywords', label: 'Required keywords', nominal_weight: 30, weight_used: 33.8, value: 0.5, points: 16.9, detail: 'Half found.', matched: [], missing: [] },
    { key: 'education', label: 'Education relevance', nominal_weight: 10, weight_used: 0, value: null, points: 0, detail: 'No degree stated.', matched: [], missing: [] },
    { key: 'structure', label: 'Resume structure', nominal_weight: 10, weight_used: 10, value: 0.8, points: 8, detail: 'Checklist 80.', matched: [], missing: [] },
  ],
}

describe('ScoreBreakdown', () => {
  it('shows weights, results and points, and marks what could not be measured', () => {
    render(<ScoreBreakdown scoring={scoring} />)
    const rows = screen.getAllByRole('row')

    const keywords = within(rows[1])
    expect(keywords.getByText('Required keywords')).toBeInTheDocument()
    expect(keywords.getByText('counts as 33.8')).toBeInTheDocument()
    expect(keywords.getByText('50%')).toBeInTheDocument()
    expect(keywords.getByText('16.9')).toBeInTheDocument()

    const education = within(rows[2])
    expect(education.getByText('n/a')).toBeInTheDocument()
    expect(education.queryByText(/counts as/)).toBeNull()

    expect(within(rows[3]).queryByText(/counts as/)).toBeNull()
    expect(screen.getByText('ATS-style match score')).toBeInTheDocument()
    expect(screen.getByText('55.5')).toBeInTheDocument()
    expect(screen.getByText(/not the score of any real applicant tracking system/)).toBeInTheDocument()
  })
})
