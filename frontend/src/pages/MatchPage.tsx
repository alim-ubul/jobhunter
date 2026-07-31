import { useState } from 'react'
import { http, errMsg } from '../api/client'
import { useAppStore } from '../stores/useAppStore'
import type { JobPost, MatchReport, ResumeRow } from '../types'
import ScoreRing from '../components/ScoreRing'

const CONFIDENCE_LABEL = { low: '低（信息不足）', medium: '中', high: '高' } as const

/** 匹配分析：简历 × JD → 参考评分 + 差距分析（明示非权威） */
export default function MatchPage() {
  const { resumes, jobs, setJobs, setMatchReport, matchReports } = useAppStore()
  const [resumeId, setResumeId] = useState<number | ''>('')
  const [jobId, setJobId] = useState<number | ''>('')
  const [loading, setLoading] = useState(false)
  const [err, setErr] = useState('')
  const [report, setReport] = useState<MatchReport | null>(null)
  const [showJdForm, setShowJdForm] = useState(false)
  const [jdTitle, setJdTitle] = useState('')
  const [jdCompany, setJdCompany] = useState('')
  const [jdText, setJdText] = useState('')
  const [jdSaving, setJdSaving] = useState(false)

  const submitJd = async () => {
    setJdSaving(true)
    try {
      const resp = await http.post('/jobs', { title: jdTitle, company: jdCompany, raw_text: jdText })
      const j: JobPost = resp.data.job
      setJobs([j, ...jobs.filter((x) => x.id !== j.id)])
      setJobId(j.id)
      setShowJdForm(false)
      setJdTitle('')
      setJdCompany('')
      setJdText('')
    } catch (e) {
      setErr(errMsg(e))
    } finally {
      setJdSaving(false)
    }
  }

  const key = `${resumeId}:${jobId}`

  const run = async () => {
    if (!resumeId || !jobId) return
    setLoading(true)
    setErr('')
    try {
      const resp = await http.post('/match', { resume_id: resumeId, job_post_id: jobId })
      const r: MatchReport = resp.data.report
      setMatchReport(key, r)
      setReport(r)
    } catch (e) {
      setErr(errMsg(e))
      setReport(null)
    } finally {
      setLoading(false)
    }
  }

  const showReport = report ?? matchReports[key]

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-semibold">匹配分析</h2>
        <p className="muted mt-1 text-sm">评估简历与岗位 JD 的匹配度，输出参考评分与差距清单（F2）</p>
      </div>

      <div className="card flex flex-wrap items-end gap-3">
        <div className="min-w-[200px] flex-1">
          <label className="muted mb-1 block text-xs">选择简历</label>
          <select className="input" value={resumeId} onChange={(e) => { setResumeId(Number(e.target.value) || ''); setReport(null) }}>
            <option value="">— 请选择 —</option>
            {resumes.map((r: ResumeRow) => (
              <option key={r.id} value={r.id}>{r.parsed.name || `简历 #${r.id}`} · {r.parsed.position_intent || '未填意向'}</option>
            ))}
          </select>
        </div>
        <div className="min-w-[200px] flex-1">
          <label className="muted mb-1 block text-xs">选择岗位 JD</label>
          <select className="input" value={jobId} onChange={(e) => { setJobId(Number(e.target.value) || ''); setReport(null) }}>
            <option value="">— 请选择 —</option>
            {jobs.map((j: JobPost) => (
              <option key={j.id} value={j.id}>{j.title} · {j.company || '未填公司'}</option>
            ))}
          </select>
          <button className="muted mt-1 text-xs underline-offset-2 hover:underline" onClick={() => setShowJdForm((v) => !v)}>
            {showJdForm ? '收起 JD 录入' : '+ 录入新 JD'}
          </button>
        </div>
        <button className="btn-primary" disabled={loading || !resumeId || !jobId} onClick={run}>
          {loading ? '分析中…' : '生成匹配报告'}
        </button>
      </div>

      {showJdForm && (
        <div className="card space-y-3">
          <h3 className="text-sm font-medium">录入新 JD（手动粘贴，无爬虫）</h3>
          <div className="grid gap-3 md:grid-cols-[1fr_1fr_2fr]">
            <input className="input" placeholder="岗位标题" value={jdTitle} onChange={(e) => setJdTitle(e.target.value)} />
            <input className="input" placeholder="公司（选填）" value={jdCompany} onChange={(e) => setJdCompany(e.target.value)} />
          </div>
          <textarea className="input min-h-[140px]" placeholder="粘贴完整 JD 文本（至少 20 字）" value={jdText} onChange={(e) => setJdText(e.target.value)} />
          <div className="flex justify-end">
            <button className="btn-primary" disabled={jdSaving || !jdTitle || jdText.length < 20} onClick={submitJd}>
              {jdSaving ? '保存中…' : '保存 JD'}
            </button>
          </div>
        </div>
      )}

      {err && <div className="rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700 dark:bg-red-950 dark:text-red-300">{err}</div>}

      {showReport ? (
        <div className="space-y-6">
          {/* 评分 + 置信度 */}
          <div className="card flex flex-wrap items-center gap-8">
            <ScoreRing score={showReport.score} />
            <div className="min-w-[200px] space-y-1.5 text-sm">
              <div className="muted">置信度：{CONFIDENCE_LABEL[showReport.confidence]}</div>
              <div className="muted">硬性要求命中 {showReport.hard_matches.length} 项 · 待核对 {showReport.hard_misses.length} 项</div>
              <div className="muted text-xs">Prompt v{showReport.prompt_version} · {new Date(showReport.created_at).toLocaleString('zh-CN')}</div>
              <div className="mt-2 rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-700 dark:bg-amber-950 dark:text-amber-300">{showReport.disclaimer}</div>
            </div>
          </div>

          <div className="grid gap-6 md:grid-cols-2">
            <div className="card space-y-2">
              <h3 className="text-sm font-medium">✓ 硬性要求命中</h3>
              {showReport.hard_matches.length === 0 && <p className="muted text-sm">无</p>}
              {showReport.hard_matches.map((m, i) => <p key={i} className="text-sm">· {m}</p>)}
              <h3 className="pt-4 text-sm font-medium">✕ 硬性要求待核对</h3>
              {showReport.hard_misses.length === 0 && <p className="muted text-sm">无</p>}
              {showReport.hard_misses.map((m, i) => <p key={i} className="text-sm text-amber-600 dark:text-amber-400">· {m}</p>)}
            </div>
            <div className="card space-y-2">
              <h3 className="text-sm font-medium">优势</h3>
              {showReport.strengths.map((s, i) => <p key={i} className="text-sm">· {s}</p>)}
              <h3 className="pt-4 text-sm font-medium">差距</h3>
              {showReport.gaps.map((g, i) => <p key={i} className="text-sm">· {g}</p>)}
            </div>
          </div>

          <div className="card space-y-2">
            <h3 className="text-sm font-medium">可执行建议</h3>
            <ol className="list-decimal space-y-1 pl-5 text-sm">
              {showReport.advice.map((a, i) => <li key={i}>{a}</li>)}
            </ol>
          </div>
        </div>
      ) : (
        <div className="card flex items-center justify-center py-16 text-slate-400">
          选择简历与 JD 后生成报告 · 同组合重复查询不重复计费
        </div>
      )}
    </div>
  )
}
