import { NavLink } from 'react-router-dom'
import { useAppStore } from '../stores/useAppStore'

const NAV = [
  { to: '/dashboard', label: '求职看板', icon: '◫' },
  { to: '/resumes', label: '简历管理', icon: '▤' },
  { to: '/match', label: '匹配分析', icon: '◎' },
  { to: '/optimize', label: '优化中心', icon: '✎' },
  { to: '/interview', label: '面试预测', icon: '❏' },
]

const THEMES: { key: 'light' | 'dark' | 'system'; label: string }[] = [
  { key: 'light', label: '☀' },
  { key: 'dark', label: '☾' },
  { key: 'system', label: '◐' },
]

export default function Layout({ children }: { children: React.ReactNode }) {
  const { theme, setTheme } = useAppStore()

  return (
    <div className="flex min-h-screen">
      {/* 侧边导航 */}
      <aside className="fixed inset-y-0 left-0 z-20 hidden w-56 flex-col border-r border-slate-200 bg-white px-4 py-6 dark:border-slate-800 dark:bg-slate-900 md:flex">
        <div className="mb-8 px-2">
          <h1 className="text-lg font-semibold tracking-tight">JobHunter</h1>
          <p className="muted text-xs">AI 求职全流程助手</p>
        </div>
        <nav className="flex flex-col gap-1">
          {NAV.map((n) => (
            <NavLink
              key={n.to}
              to={n.to}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm transition ${
                  isActive
                    ? 'bg-indigo-600 font-medium text-white'
                    : 'text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800'
                }`
              }
            >
              <span className="text-base">{n.icon}</span>
              {n.label}
            </NavLink>
          ))}
        </nav>
        <div className="mt-auto px-2 text-xs leading-relaxed text-slate-400 dark:text-slate-500">
          MVP v0.3 · 真实模型
          <br />
          F1 解析 · F2 匹配 · F3 优化 · F5 预测 · F6 版本 · F7 追踪
        </div>
      </aside>

      {/* 主区 */}
      <div className="flex min-w-0 flex-1 flex-col md:pl-56">
        <header className="sticky top-0 z-10 flex items-center justify-between border-b border-slate-200 bg-white/80 px-6 py-3 backdrop-blur dark:border-slate-800 dark:bg-slate-950/80">
          <div className="flex items-center gap-2 md:hidden">
            <span className="text-sm font-semibold">JobHunter</span>
          </div>
          <div className="muted hidden text-sm md:block">AI 求职全流程智能体 · 代码质量与护栏由资深工程师把关</div>
          <div className="flex items-center gap-1 rounded-lg border border-slate-200 p-0.5 dark:border-slate-700">
            {THEMES.map((t) => (
              <button
                key={t.key}
                title={t.key}
                onClick={() => setTheme(t.key)}
                className={`rounded-md px-2 py-1 text-sm transition ${
                  theme === t.key ? 'bg-indigo-600 text-white' : 'muted hover:bg-slate-100 dark:hover:bg-slate-800'
                }`}
              >
                {t.label}
              </button>
            ))}
          </div>
        </header>

        {/* 移动端导航 */}
        <nav className="flex gap-1 overflow-x-auto border-b border-slate-200 px-4 py-2 dark:border-slate-800 md:hidden">
          {NAV.map((n) => (
            <NavLink
              key={n.to}
              to={n.to}
              className={({ isActive }) =>
                `whitespace-nowrap rounded-lg px-3 py-1.5 text-sm ${
                  isActive ? 'bg-indigo-600 text-white' : 'muted'
                }`
              }
            >
              {n.label}
            </NavLink>
          ))}
        </nav>

        <main className="mx-auto w-full max-w-6xl flex-1 px-6 py-8">{children}</main>
      </div>
    </div>
  )
}
