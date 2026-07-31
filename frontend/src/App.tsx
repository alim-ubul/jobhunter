import { useEffect } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'
import Layout from './components/Layout'
import DashboardPage from './pages/DashboardPage'
import ResumesPage from './pages/ResumesPage'
import MatchPage from './pages/MatchPage'
import OptimizePage from './pages/OptimizePage'
import InterviewPage from './pages/InterviewPage'
import { useAppStore } from './stores/useAppStore'

export default function App() {
  const refreshAll = useAppStore((s) => s.refreshAll)

  useEffect(() => {
    refreshAll().catch(() => {})
  }, [refreshAll])

  return (
    <Layout>
      <Routes>
        <Route path="/" element={<Navigate to="/dashboard" replace />} />
        <Route path="/dashboard" element={<DashboardPage />} />
        <Route path="/resumes" element={<ResumesPage />} />
        <Route path="/match" element={<MatchPage />} />
        <Route path="/optimize" element={<OptimizePage />} />
        <Route path="/interview" element={<InterviewPage />} />
      </Routes>
    </Layout>
  )
}
