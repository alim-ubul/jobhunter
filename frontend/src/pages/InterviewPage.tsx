import { useState } from 'react'
import { http, errMsg } from '../api/client'
import { useAppStore } from '../stores/useAppStore'
import type { InterviewQuestionItem, JobPost } from '../types'

const CATEGORY_META: Record<string, { label: string; color: string }> = {
  tech: { label: '技术深挖', color: 'bg-blue-100 text-blue-700 dark:bg-blue-950 dark:text-blue-300' },
  project: { label: '项目拷问', color: 'bg-violet-100 text-violet-700 dark:bg-violet-950 dark:text-violet-300' },
  behavior: { label: '行为面试', color: 'bg-amber-100 text-amber-700 dark:bg-amber-950 dark:text-amber-300' },
  fundamental: { label: '基础动机', color: 'bg-emerald-100 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300' },
}

const DIFF_LABEL: Record<string, string> = { low: '易', medium: '中', high: '难' }
const DIFF_COLOR: Record<string, string> = {
  low: 'text-emerald-600 dark:text-emerald-400',
  medium: 'text-amber-600 dark:text-amber-400',
  high: 'text-red-600 dark:text-red-400',
}

/** F5 面试预测：基于简历反向生成面试题（锚点来自简历事实），可对指定 JD 定向生成 */
export default function InterviewPage() {
  const { resumes, jobs } = useAppStore()
  const [resumeId, setResumeId] = useState<number | ''>('')
  const [jobId, setJobId] = useState<number | ''>('')
  const [loading, setLoading] = useState(false)
  const [err, setErr] = useState('')
  const [items, setItems] = useState<InterviewQuestionItem[] | null>(null)
  const [expanded, setExpanded] = useState<Set<number>>(new Set())

  const generate = async () => {
    if (!resumeId) return
    setLoading(true)
    setErr('')
    try {
      const resp = await http.post(`/resumes/${resumeId}/interview-questions`, {
        job_post_id: jobId || 0,
      })
      setItems(resp.data.items)
    } catch (e) {
      setErr(errMsg(e))
      setItems(null)
    } finally {
      setLoading(false)
    }
  }

  const toggle = (id: number) => {
    setExpanded((prev) => {
      const next = new Set(prev)
      next.has(id) ? next.delete(id) : next.add(id)
      return next
    })
  }

  const groups: [string, InterviewQuestionItem[]][] = items
    ? (['tech', 'project', 'behavior', 'fundamental'] as const)
        .map((c) => [c, items.filter((i) => i.category === c)] as [string, InterviewQuestionItem[]])
        .filter(([, list]) => list.length > 0)
    : []

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-semibold">面试预测</h2>
        <p className="muted mt-1 text-sm">基于简历事实反向生成面试问题：技术深挖 · 项目拷问 · 行为面试 · 基础动机（F5）</p>
      </div>

      <div className="card flex flex-wrap items-end gap-3">
        <div className="min-w-[200px] flex-1">
          <label className="muted mb-1 block text-xs">选择简历</label>
          <select className="input" value={resumeId} onChange={(e) => { setResumeId(Number(e.target.value) || ''); setItems(null) }}>
            <option value="">— 请选择 —</option>
            {resumes.map((r) => (
              <option key={r.id} value={r.id}>{r.parsed.name || `简历 #${r.id}`} · {r.parsed.position_intent || '未填意向'}</option>
            ))}
          </select>
        </div>
        <div className="min-w-[200px] flex-1">
          <label className="muted mb-1 block text-xs">目标岗位（可选，定向预测）</label>
          <select className="input" value={jobId} onChange={(e) => { setJobId(Number(e.target.value) || ''); setItems(null) }}>
            <option value="">— 通用预测 —</option>
            {jobs.map((j: JobPost) => (
              <option key={j.id} value={j.id}>{j.title} · {j.company || '未填公司'}</option>
            ))}
          </select>
        </div>
        <button className="btn-primary" disabled={loading || !resumeId} onClick={generate}>
          {loading ? '生成中…' : '生成预测题'}
        </button>
      </div>

      {err && <div className="rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700 dark:bg-red-950 dark:text-red-300">{err}</div>}

      {items && items.length === 0 && (
        <div className="card py-10 text-center text-sm text-slate-400">简历信息不足，无法生成（铁律 7：不硬凑题目）</div>
      )}

      {groups.map(([cat, list]) => (
        <div key={cat}>
          <h3 className="mb-3 flex items-center gap-2 text-sm font-medium">
            <span className={`rounded-full px-2.5 py-0.5 text-xs ${CATEGORY_META[cat].color}`}>{CATEGORY_META[cat].label}</span>
            <span className="muted">{list.length} 题</span>
          </h3>
          <div className="space-y-3">
            {list.map((q) => (
              <div key={q.id} className="card">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className={`text-sm font-medium ${DIFF_COLOR[q.difficulty]}`}>[{DIFF_LABEL[q.difficulty]}]</span>
                      <span className="text-sm font-medium">{q.question}</span>
                    </div>
                    <div className="muted mt-1.5 text-xs">考察点：{q.intent}</div>
                  </div>
                  {q.follow_ups.length > 0 && (
                    <button className="btn-ghost shrink-0 !px-3 !py-1 text-xs" onClick={() => toggle(q.id)}>
                      {expanded.has(q.id) ? '收起追问' : `追问 ${q.follow_ups.length}`}
                    </button>
                  )}
                </div>

                {expanded.has(q.id) && q.follow_ups.length > 0 && (
                  <div className="mt-3 rounded-lg bg-slate-50 px-3 py-2 text-sm text-slate-600 dark:bg-slate-800/60 dark:text-slate-300">
                    {q.follow_ups.map((f, i) => (
                      <div key={i} className="mb-1 last:mb-0">· {f}</div>
                    ))}
                  </div>
                )}

                <div className="mt-3 rounded-lg border-l-2 border-indigo-300 bg-indigo-50/60 px-3 py-2 text-sm text-slate-600 dark:border-indigo-700 dark:bg-indigo-950/40 dark:text-slate-300">
                  <span className="font-medium text-indigo-700 dark:text-indigo-300">回答方向</span>
                  <p className="mt-0.5 leading-relaxed">{q.answer_hint}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      ))}
    </div>
  )
}
