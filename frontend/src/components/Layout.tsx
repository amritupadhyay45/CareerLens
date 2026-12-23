import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import { useAuth } from '../hooks/useAuth'
import ThemeToggle from './ThemeToggle'

const NAV_ITEMS = [
  { to: '/', label: 'Dashboard', end: true, icon: 'M3 12l9-9 9 9M5 10v10h5v-6h4v6h5V10' },
  {
    to: '/resumes',
    label: 'My resumes',
    end: false,
    icon: 'M7 3h7l5 5v13H7zM14 3v5h5M10 13h6M10 17h6',
  },
  {
    to: '/applications',
    label: 'Applications',
    end: false,
    icon: 'M4 7h16v12H4zM9 7V5h6v2M4 12h16',
  },
  {
    to: '/analyses/new',
    label: 'New analysis',
    end: false,
    icon: 'M12 5v14M5 12h14',
  },
]

function NavIcon({ path }: { path: string }) {
  return (
    <svg
      viewBox="0 0 24 24"
      className="h-5 w-5 shrink-0"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.8}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d={path} />
    </svg>
  )
}

const linkClass = ({ isActive }: { isActive: boolean }) =>
  `flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition ${
    isActive
      ? 'bg-indigo-50 text-indigo-700'
      : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
  }`

function initials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean)
  return (parts[0]?.[0] ?? '?').toUpperCase() + (parts[1]?.[0] ?? '').toUpperCase()
}

export default function Layout() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const displayName = user?.full_name || user?.email || ''

  const handleLogout = () => {
    logout()
    navigate('/login')
  }

  return (
    <div className="min-h-screen bg-slate-50 md:flex">
      <aside className="sticky top-0 hidden h-screen w-60 shrink-0 flex-col border-r border-slate-200 bg-white md:flex">
        <div className="px-5 py-5 text-lg font-semibold text-slate-900">
          Career<span className="text-indigo-600">Lens</span>
        </div>
        <nav className="flex-1 space-y-1 px-3" aria-label="Main">
          {NAV_ITEMS.map((item) => (
            <NavLink key={item.to} to={item.to} end={item.end} className={linkClass}>
              <NavIcon path={item.icon} />
              {item.label}
            </NavLink>
          ))}
        </nav>
        <div className="border-t border-slate-200 p-4">
          <div className="flex items-center gap-3">
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-indigo-100 text-sm font-semibold text-indigo-700">
              {initials(displayName)}
            </span>
            <div className="min-w-0">
              <p className="truncate text-sm font-medium text-slate-800">{displayName}</p>
              {user?.full_name && (
                <p className="truncate text-xs text-slate-500">{user.email}</p>
              )}
            </div>
          </div>
          <div className="mt-3 flex gap-2">
            <ThemeToggle />
            <button
              type="button"
              onClick={handleLogout}
              className="flex-1 rounded-md border border-slate-300 px-3 py-1.5 text-sm text-slate-700 hover:bg-slate-100"
            >
              Log out
            </button>
          </div>
        </div>
      </aside>

      <div className="min-w-0 flex-1">
        <header className="flex items-center justify-between border-b border-slate-200 bg-white px-4 py-3 md:hidden">
          <span className="font-semibold text-slate-900">
            Career<span className="text-indigo-600">Lens</span>
          </span>
          <nav className="flex items-center gap-1" aria-label="Main (mobile)">
            {NAV_ITEMS.map((item) => (
              <NavLink key={item.to} to={item.to} end={item.end} className={linkClass}>
                <NavIcon path={item.icon} />
                <span className="sr-only">{item.label}</span>
              </NavLink>
            ))}
            <ThemeToggle className="ml-1 !h-8 !w-8" />
            <button
              type="button"
              onClick={handleLogout}
              className="ml-1 rounded-md border border-slate-300 px-2 py-1 text-xs text-slate-700"
            >
              Log out
            </button>
          </nav>
        </header>
        <main className="mx-auto max-w-6xl px-4 py-8 md:px-8">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
