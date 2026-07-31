import { useState } from 'react'
import { http, errMsg } from '../api/client'
import { useAppStore } from '../stores/useAppStore'
import type { JobPost, OptimizationItem, ResumeRow } from '../types'

/** 优化中心：简历 × JD → 逐条优化建议（原文→改后→理由→采纳/拒绝），占位符条目高亮提醒补数据 */
export default function OptimizePage() {
  const { resumes, jobs, setOptimizations, optimizations } = useAppStore()
  const [resumeId, setResumeId] = useState<number | ''>('')
  const [jobId, setJobId] = useState<number | ''>('')
  const [loading, setLoading] = useState(false)
  const [applying, setApplying] = useState(false)
  const [msg, setMsg] = useState<string | null>(null)
  const [err, setErr] = useState('')

  const run = async () => {
    if (!resumeId || !jobId) return
    setLoading(true)
    setErr('')
    try {
      const resp = await http.post(`/resumes/${resumeId}/optimize`, { job_post_id: jobId })
      setOptimizations(resp.data.items)
    } catch (e) {
      setErr(errMsg(e))
      setOptimizations([])
    } finally {
      setLoading(false)
    }
  }

  const accept = async (item: OptimizationItem, accepted: boolean) => {
    try {
      const resp = await http.patch(`/optimizations/${item.id}`, { accepted })
      const updated: OptimizationItem = resp.data.item
      setOptimizations(optimizations.map((o) => (o.id === updated.id ? updated : o)))
    } catch (e) {
      setErr(errMsg(e))
    }
  }

  const acceptedIds = optimizations.filter((o) => o.accepted === true).map((o) => o.id)

  const applyAsVersion = async () => {
    if (!resumeId || acceptedIds.length === 0) return
    setErr('')
    setMsg(null)
    setApplying(true)
    try {
      const resp = await http.post(`/resumes/${resumeId}/apply-optimizations`, {
        optimization_ids: acceptedIds,
        label: `优化版-${jobs.find((j) => j.id === jobId)?.title || '通用'}`,
        note: `应用 ${acceptedIds.length} 条已采纳优化建议（F6 一键应用）`,
      })
      const d = resp.data
      setMsg(`✓ 已生成新版本 v${d.version.version_no}「${d.version.label}」：应用 ${d.applied.length} 条，跳过 ${d.skipped.length} 条`)
      // 重置采纳状态，避免重复应用
      setOptimizations(optimizations.map((o) => ({ ...o, accepted: null })))
    } catch (e) {
      setErr(errMsg(e))
    } finally {
      setApplying(false)
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-semibold">优化中心</h2>
        <p className="muted mt-1 text-sm">针对目标 JD 逐句优化简历表达。AI 只改表达、不编造事实，量化数字以占位符提醒你补数据（F3）</p>
      </div>

      <div className="card flex flex-wrap items-end gap-3">
        <div className="min-w-[200px] flex-1">
          <label className="muted mb-1 block text-xs">选择简历</label>
          <select className="input" value={resumeId} onChange={(e) => setResumeId(Number(e.target.value) || '')}>
            <option value="">— 请选择 —</option>
            {resumes.map((r: ResumeRow) => (
              <option key={r.id} value={r.id}>{r.parsed.name || `简历 #${r.id}`} · {r.parsed.position_intent || '未填意向'}</option>
            ))}
          </select>
        </div>
        <div className="min-w-[200px] flex-1">
          <label className="muted mb-1 block text-xs">选择岗位 JD</label>
          <select className="input" value={jobId} onChange={(e) => setJobId(Number(e.target.value) || '')}>
            <option value="">— 请选择 —</option>
            {jobs.map((j: JobPost) => (
              <option key={j.id} value={j.id}>{j.title} · {j.company || '未填公司'}</option>
            ))}
          </select>
        </div>
        <button className="btn-primary" disabled={loading || !resumeId || !jobId} onClick={run}>
          {loading ? '优化中…' : '生成优化建议'}
        </button>
      </div>

      {err && <div className="rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700 dark:bg-red-950 dark:text-red-300">{err}</div>}
      {msg && <div className="rounded-lg bg-emerald-50 px-4 py-3 text-sm text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300">{msg}</div>}

      {optimizations.length > 0 ? (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="muted text-sm">共 {optimizations.length} 条建议 · 黄色边框 = 含待补充数据的占位符 · 已采纳 {acceptedIds.length} 条</div>
            <button className="btn-primary" disabled={applying || acceptedIds.length === 0} onClick={applyAsVersion}>
              {applying ? '应用并生成版本中…' : `✓ 应用已采纳建议为新版本（${acceptedIds.length}）`}
            </button>
          </div>
          {optimizations.map((item) => (
            <div key={item.id} className={`card space-y-3 ${item.need_user_input ? 'border-amber-400 dark:border-amber-600' : ''}`}>
              <div className="flex items-center justify-between gap-2">
                <span className="tag">
                  {item.item_type === 'summary' ? '个人总结' : item.item_ref}
                </span>
                <span className={`muted text-xs ${item.accepted === true ? 'text-emerald-600 dark:text-emerald-400' : item.accepted === false ? 'text-red-500' : ''}`}>
                  {item.accepted === true ? '✓ 已采纳' : item.accepted === false ? '✕ 已拒绝' : '待决定'}
                </span>
              </div>

              {item.need_user_input && (
                <div className="rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-700 dark:bg-amber-950 dark:text-amber-300">
                  ⚠ 需你补充数据：{item.placeholders.join('、')} —— 补充完整后才可写进正式简历，防止 AI 编造数字
                </div>
              )}

              <div className="grid gap-3 md:grid-cols-2">
                <div>
                  <div className="muted mb-1 text-xs">原文</div>
                  <div className="rounded-lg bg-slate-50 p-3 text-sm text-slate-500 line-through decoration-slate-300 dark:bg-slate-800 dark:text-slate-400">
                    {item.original_text}
                  </div>
                </div>
                <div>
                  <div className="muted mb-1 text-xs">改后</div>
                  <div className="rounded-lg bg-indigo-50 p-3 text-sm text-slate-800 dark:bg-indigo-950 dark:text-slate-200">
                    {item.optimized_text}
                  </div>
                </div>
              </div>

              <div className="text-sm">
                <span className="muted text-xs">优化理由：</span> {item.reason}
              </div>

              <div className="flex gap-2">
                <button className="btn-primary !px-3 !py-1.5 text-xs" disabled={item.accepted === true} onClick={() => accept(item, true)}>
                  ✓ 采纳
                </button>
                <button className="btn-ghost !px-3 !py-1.5 text-xs" disabled={item.accepted === false} onClick={() => accept(item, false)}>
                  ✕ 拒绝
                </button>
              </div>
            </div>
          ))}
        </div>
      ) : (
        <div className="card flex items-center justify-center py-16 text-slate-400">
          选择简历与 JD 生成逐条优化建议
        </div>
      )}
    </div>
  )
}
