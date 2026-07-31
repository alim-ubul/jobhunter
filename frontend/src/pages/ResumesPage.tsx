import { useCallback, useEffect, useRef, useState } from 'react'
import { http, errMsg } from '../api/client'
import { useAppStore } from '../stores/useAppStore'
import type { Experience, ParsedResume, ResumeRow } from '../types'

const EMPTY_EXP: Experience = { type: 'work', title: '', org: '', period: '', bullets: [] }

interface VersionRow {
  id: number
  version_no: number
  label: string
  source: string
  note: string
  created_at: string
}

interface DiffChange {
  field: string
  type: 'field' | 'add' | 'remove' | 'count' | 'text'
  old?: string | number
  new?: string | number
  value?: string
}

/** 简历管理：上传 → 解析 → 结构化编辑（用户可修正）→ 保存 + 多版本管理（F6） */
export default function ResumesPage() {
  const { resumes, setResumes } = useAppStore()
  const [selectedId, setSelectedId] = useState<number | null>(null)
  const [draft, setDraft] = useState<ParsedResume | null>(null)
  const [loading, setLoading] = useState(false)
  const [msg, setMsg] = useState<{ type: 'ok' | 'err'; text: string } | null>(null)
  const fileRef = useRef<HTMLInputElement>(null)

  // F6 版本状态
  const [versions, setVersions] = useState<VersionRow[]>([])
  const [versionLabel, setVersionLabel] = useState('')
  const [savingVersion, setSavingVersion] = useState(false)
  const [diffChanges, setDiffChanges] = useState<DiffChange[] | null>(null)
  const [diffLabel, setDiffLabel] = useState('')

  const selected = resumes.find((r) => r.id === selectedId) ?? null

  useEffect(() => {
    if (selected && !draft) setDraft(JSON.parse(JSON.stringify(selected.parsed)))
    if (selectedId) loadVersions(selectedId)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedId])

  const loadVersions = async (rid: number) => {
    try {
      const resp = await http.get(`/resumes/${rid}/versions`)
      setVersions(resp.data.versions)
    } catch {
      setVersions([])
    }
  }

  const saveVersion = async () => {
    if (!selectedId) return
    setSavingVersion(true)
    try {
      await http.post(`/resumes/${selectedId}/versions`, { label: versionLabel || `版本 ${versions.length + 1}` })
      setVersionLabel('')
      setMsg({ type: 'ok', text: '已保存为版本快照' })
      await loadVersions(selectedId)
    } catch (e) {
      flash('err', errMsg(e))
    } finally {
      setSavingVersion(false)
    }
  }

  const applyVersion = async (v: VersionRow) => {
    if (!selectedId) return
    try {
      const resp = await http.post(`/resumes/${selectedId}/versions/${v.id}/apply`)
      const row: ResumeRow = resp.data.resume
      setResumes(resumes.map((r) => (r.id === row.id ? row : r)))
      setDraft(JSON.parse(JSON.stringify(row.parsed)))
      flash('ok', `已切换到 v${v.version_no}「${v.label}」`)
    } catch (e) {
      flash('err', errMsg(e))
    }
  }

  const showDiff = async (v: VersionRow) => {
    if (!selectedId) return
    try {
      const resp = await http.get(`/resumes/${selectedId}/versions/${v.id}/diff`)
      setDiffChanges(resp.data.changes)
      setDiffLabel(v.label)
    } catch (e) {
      flash('err', errMsg(e))
    }
  }

  const flash = (type: 'ok' | 'err', text: string) => {
    setMsg({ type, text })
    setTimeout(() => setMsg(null), 4000)
  }

  const onUpload = async (file: File) => {
    setLoading(true)
    try {
      const fd = new FormData()
      fd.append('file', file)
      const resp = await http.post('/resumes', fd)
      const row: ResumeRow = resp.data.resume
      setResumes([row, ...resumes.filter((r) => r.id !== row.id)])
      setSelectedId(row.id)
      setDraft(JSON.parse(JSON.stringify(row.parsed)))
      flash('ok', `解析成功（${resp.data.warnings?.length || 0} 条提示）`)
    } catch (e) {
      flash('err', errMsg(e))
    } finally {
      setLoading(false)
      if (fileRef.current) fileRef.current.value = ''
    }
  }

  const onSave = useCallback(async () => {
    if (!selectedId || !draft) return
    try {
      const resp = await http.put(`/resumes/${selectedId}`, { parsed: draft })
      const row: ResumeRow = resp.data.resume
      setResumes(resumes.map((r) => (r.id === row.id ? row : r)))
      flash('ok', '修正已保存')
    } catch (e) {
      flash('err', errMsg(e))
    }
  }, [selectedId, draft, resumes, setResumes])

  const patch = (fn: (d: ParsedResume) => void) => {
    if (!draft) return
    const next = JSON.parse(JSON.stringify(draft))
    fn(next)
    setDraft(next)
  }

  const patchExp = (key: 'education' | 'work_experience' | 'projects', idx: number, fn: (e: Experience) => void) => {
    if (!draft) return
    const next = JSON.parse(JSON.stringify(draft))
    fn(next[key][idx])
    setDraft(next)
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-semibold">简历管理</h2>
          <p className="muted mt-1 text-sm">上传简历自动结构化解析，解析结果可人工修正后保存（F1）</p>
        </div>
        <button className="btn-primary" disabled={loading} onClick={() => fileRef.current?.click()}>
          {loading ? '解析中…' : '+ 上传简历（pdf/txt/md）'}
        </button>
        <input ref={fileRef} type="file" accept=".pdf,.txt,.md" className="hidden" onChange={(e) => e.target.files?.[0] && onUpload(e.target.files[0])} />
      </div>

      {msg && (
        <div className={`rounded-lg px-4 py-3 text-sm ${msg.type === 'ok' ? 'bg-emerald-50 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300' : 'bg-red-50 text-red-700 dark:bg-red-950 dark:text-red-300'}`}>
          {msg.text}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-[260px_1fr]">
        {/* 简历列表 */}
        <div className="card h-fit space-y-2">
          <div className="text-sm font-medium">我的简历</div>
          {resumes.length === 0 && <p className="muted py-6 text-center text-sm">还没有简历，先上传一份</p>}
          {resumes.map((r) => (
            <button
              key={r.id}
              onClick={() => { setSelectedId(r.id); setDraft(JSON.parse(JSON.stringify(r.parsed))) }}
              className={`w-full rounded-lg px-3 py-2.5 text-left text-sm transition ${r.id === selectedId ? 'bg-indigo-600 text-white' : 'hover:bg-slate-100 dark:hover:bg-slate-800'}`}
            >
              <div className="font-medium">{r.parsed.name || `简历 #${r.id}`}</div>
              <div className={`text-xs ${r.id === selectedId ? 'text-indigo-100' : 'muted'}`}>
                {r.parsed.position_intent || '未填意向'} · {r.file_type}
              </div>
            </button>
          ))}
        </div>

        {/* 解析编辑表单 */}
        {draft ? (
          <div className="card space-y-5">
            <div className="flex items-center justify-between">
              <h3 className="font-medium">结构化解析结果（可直接修正）</h3>
              <button className="btn-primary" onClick={onSave}>保存修正</button>
            </div>

            {/* 基本信息 */}
            <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
              {(
                [
                  ['name', '姓名'],
                  ['phone', '电话'],
                  ['email', '邮箱'],
                  ['city', '城市'],
                  ['position_intent', '求职意向'],
                  ['years_experience', '工作年限'],
                ] as const
              ).map(([k, label]) => (
                <div key={k}>
                  <label className="muted mb-1 block text-xs">{label}</label>
                  <input className="input" value={draft[k] as string} onChange={(e) => patch((d) => { d[k] = e.target.value as never })} />
                </div>
              ))}
            </div>

            {/* 技能 */}
            <div>
              <label className="muted mb-1 block text-xs">技能标签（回车添加）</label>
              <div className="flex flex-wrap gap-2">
                {draft.skills.map((s, i) => (
                  <span key={i} className="tag">
                    {s}
                    <button className="ml-1 opacity-60 hover:opacity-100" onClick={() => patch((d) => { d.skills.splice(i, 1) })}>×</button>
                  </span>
                ))}
                <input
                  className="input w-32"
                  placeholder="+ 技能"
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' && (e.target as HTMLInputElement).value.trim()) {
                      patch((d) => { d.skills.push((e.target as HTMLInputElement).value.trim()) })
                      ;(e.target as HTMLInputElement).value = ''
                    }
                  }}
                />
              </div>
            </div>

            {/* 经历分组 */}
            {(
              [
                ['education', '教育背景'],
                ['work_experience', '工作经历'],
                ['projects', '项目经历'],
              ] as const
            ).map(([key, label]) => (
              <div key={key}>
                <div className="mb-2 flex items-center justify-between">
                  <label className="text-sm font-medium">{label}</label>
                  <button className="btn-ghost !px-3 !py-1 text-xs" onClick={() => patch((d) => { d[key].push({ ...EMPTY_EXP, type: key === 'education' ? 'education' : key === 'work_experience' ? 'work' : 'project' }) })}>
                    + 添加
                  </button>
                </div>
                <div className="space-y-3">
                  {draft[key].map((exp, i) => (
                    <div key={i} className="rounded-lg border border-slate-200 p-3 dark:border-slate-700">
                      <div className="grid grid-cols-1 gap-2 md:grid-cols-3">
                        <input className="input" placeholder="标题/学校" value={exp.title} onChange={(e) => patchExp(key, i, (x) => { x.title = e.target.value })} />
                        <input className="input" placeholder="组织/公司" value={exp.org} onChange={(e) => patchExp(key, i, (x) => { x.org = e.target.value })} />
                        <input className="input" placeholder="时间（保留原文）" value={exp.period} onChange={(e) => patchExp(key, i, (x) => { x.period = e.target.value })} />
                      </div>
                      {exp.bullets.map((b, bi) => (
                        <div key={bi} className="mt-2 flex gap-2">
                          <input className="input" value={b} onChange={(e) => patchExp(key, i, (x) => { x.bullets[bi] = e.target.value })} />
                          <button className="btn-ghost !px-3 text-xs" onClick={() => patchExp(key, i, (x) => { x.bullets.splice(bi, 1) })}>×</button>
                        </div>
                      ))}
                      <button
                        className="btn-ghost mt-2 !px-3 !py-1 text-xs"
                        onClick={() => patchExp(key, i, (x) => { x.bullets.push('') })}
                      >
                        + 要点
                      </button>
                    </div>
                  ))}
                </div>
              </div>
            ))}

            {/* 个人总结 */}
            <div>
              <label className="muted mb-1 block text-xs">个人总结</label>
              <textarea className="input min-h-[80px]" value={draft.summary} onChange={(e) => patch((d) => { d.summary = e.target.value })} />
            </div>

            {/* F6 版本管理 */}
            <div className="border-t border-slate-200 pt-5 dark:border-slate-700">
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                <h3 className="font-medium">版本管理（F6）</h3>
                <div className="flex gap-2">
                  <input
                    className="input !w-48"
                    placeholder="版本备注，如：针对某大厂"
                    value={versionLabel}
                    onChange={(e) => setVersionLabel(e.target.value)}
                  />
                  <button className="btn-ghost" disabled={savingVersion} onClick={saveVersion}>
                    {savingVersion ? '保存中…' : '保存当前为版本'}
                  </button>
                </div>
              </div>

              {versions.length === 0 ? (
                <p className="muted py-4 text-center text-sm">还没有版本快照 —— 每次重大调整前先存一个版本，随时可回退</p>
              ) : (
                <div className="space-y-2">
                  {versions.map((v) => (
                    <div key={v.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 p-3 dark:border-slate-700">
                      <div className="min-w-[200px]">
                        <div className="flex items-center gap-2">
                          <span className="text-sm font-medium">v{v.version_no} · {v.label}</span>
                          <span className="tag">{v.source}</span>
                        </div>
                        <div className="muted mt-0.5 text-xs">
                          {v.note || '无备注'} · {new Date(v.created_at).toLocaleString('zh-CN')}
                        </div>
                      </div>
                      <div className="flex gap-2">
                        <button className="btn-ghost !px-3 !py-1 text-xs" onClick={() => showDiff(v)}>对比当前</button>
                        <button className="btn-ghost !px-3 !py-1 text-xs" onClick={() => applyVersion(v)}>切换</button>
                      </div>
                    </div>
                  ))}
                </div>
              )}

              {diffChanges && (
                <div className="mt-3 rounded-lg bg-slate-50 p-3 text-sm dark:bg-slate-800/60">
                  <div className="mb-2 text-xs font-medium text-slate-500 dark:text-slate-400">
                    与「{diffLabel}」的差异（{diffChanges.length} 处）
                  </div>
                  <div className="space-y-1">
                    {diffChanges.map((c, i) => (
                      <div key={i} className="text-slate-600 dark:text-slate-300">
                        {c.type === 'field' && <>· {c.field}: {String(c.old) || '（空）'} → <b>{String(c.new) || '（空）'}</b></>}
                        {c.type === 'add' && <>· 技能新增：<b>{c.value}</b></>}
                        {c.type === 'remove' && <>· 技能移除：{c.value}</>}
                        {c.type === 'count' && <>· {c.field} 条目数：{String(c.old)} → <b>{String(c.new)}</b></>}
                        {c.type === 'text' && <>· 总结调整：{String(c.old)}… → <b>{String(c.new)}…</b></>}
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        ) : (
          <div className="card flex items-center justify-center py-20 text-slate-400">选择左侧简历查看 / 编辑解析结果</div>
        )}
      </div>
    </div>
  )
}
