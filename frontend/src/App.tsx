import { Suspense, lazy } from 'react'
import { Route, Routes } from 'react-router-dom'
import Layout from './components/Layout'
import ProtectedRoute from './components/ProtectedRoute'
import Spinner from './components/Spinner'
import ApplicationsPage from './pages/ApplicationsPage'
import LoginPage from './pages/LoginPage'
import NewAnalysisPage from './pages/NewAnalysisPage'
import OptimizePage from './pages/OptimizePage'
import RegisterPage from './pages/RegisterPage'
import ResumeReportPage from './pages/ResumeReportPage'
import ResumesPage from './pages/ResumesPage'

// Pages that import Recharts are lazy-loaded to keep the initial bundle small.
const DashboardPage = lazy(() => import('./pages/DashboardPage'))
const AnalysisDetailPage = lazy(() => import('./pages/AnalysisDetailPage'))

function NotFound() {
  return (
    <div className="flex min-h-screen items-center justify-center text-slate-600">
      Page not found.
    </div>
  )
}

export default function App() {
  return (
    <Suspense fallback={<Spinner />}>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route element={<ProtectedRoute />}>
          <Route element={<Layout />}>
            <Route index element={<DashboardPage />} />
            <Route path="applications" element={<ApplicationsPage />} />
            <Route path="resumes" element={<ResumesPage />} />
            <Route path="resumes/:id/report" element={<ResumeReportPage />} />
            <Route path="analyses/new" element={<NewAnalysisPage />} />
            <Route path="analyses/:id" element={<AnalysisDetailPage />} />
            <Route path="analyses/:id/optimize" element={<OptimizePage />} />
          </Route>
        </Route>
        <Route path="*" element={<NotFound />} />
      </Routes>
    </Suspense>
  )
}
