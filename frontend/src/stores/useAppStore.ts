import { create } from 'zustand'
import { http } from '../api/client'
import type { Application, Funnel, JobPost, MatchReport, OptimizationItem, ResumeRow } from '../types'

type Theme = 'light' | 'dark' | 'system'

interface AppState {
  theme: Theme
  setTheme: (t: Theme) => void

  resumes: ResumeRow[]
  jobs: JobPost[]
  applications: Application[]
  funnel: Funnel
  matchReports: Record<string, MatchReport>
  optimizations: OptimizationItem[]

  setResumes: (r: ResumeRow[]) => void
  setJobs: (j: JobPost[]) => void
  setApplications: (a: Application[], funnel: Funnel) => void
  setMatchReport: (key: string, r: MatchReport) => void
  setOptimizations: (o: OptimizationItem[]) => void
  refreshAll: () => Promise<void>
}

function applyTheme(t: Theme) {
  const root = document.documentElement
  const dark = t === 'dark' || (t === 'system' && matchMedia('(prefers-color-scheme: dark)').matches)
  root.classList.toggle('dark', dark)
  localStorage.setItem('jh-theme', t)
}

export const useAppStore = create<AppState>((set, get) => ({
  theme: (localStorage.getItem('jh-theme') as Theme) || 'system',
  setTheme: (t) => {
    applyTheme(t)
    set({ theme: t })
  },

  resumes: [],
  jobs: [],
  applications: [],
  funnel: {},
  matchReports: {},
  optimizations: [],

  setResumes: (r) => set({ resumes: r }),
  setJobs: (j) => set({ jobs: j }),
  setApplications: (a, funnel) => set({ applications: a, funnel }),
  setMatchReport: (key, r) => set((s) => ({ matchReports: { ...s.matchReports, [key]: r } })),
  setOptimizations: (o) => set({ optimizations: o }),

  refreshAll: async () => {
    const [res, jb, ap] = await Promise.all([
      http.get('/resumes'),
      http.get('/jobs'),
      http.get('/applications'),
    ])
    set({
      resumes: res.data.resumes,
      jobs: jb.data.jobs,
      applications: ap.data.applications,
      funnel: ap.data.funnel,
    })
  },
}))

applyTheme((localStorage.getItem('jh-theme') as Theme) || 'system')
