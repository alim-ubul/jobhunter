import { useEffect, useRef, useState } from 'react'
import * as echarts from 'echarts/core'
import { FunnelChart } from 'echarts/charts'
import { TooltipComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
import { http, errMsg } from '../api/client'
import StatusBadge from '../components/StatusBadge'
import { useAppStore } from '../stores/useAppStore'

echarts.use([FunnelChart, TooltipComponent, CanvasRenderer])

const STATUS_ORDER = ['applied', 'written_test', 'interview1', 'interview2', 'hr_round', 'offer']
const STATUS_LABELS: Record<string, string> = {
  applied: '已投递', written_test: '笔试', interview1: '一面', interview2: '二面', hr_round: 'HR 面', offer: 'Offer',
}

/** 求职看板：状态机 + 漏斗图 + 新增投递 + 状态流转 */
export default function DashboardPage() {
  const { applications, funnel, setApplications, refreshAll } = useAppStore()
  const [company, setCompany] = useState('')
  const [position, setPosition] = useState('')
  const [err, setErr] = useState('')
  const chartRef = useRef<HTMLDivElement>(null)

  // 漏斗图（ECharts）：从投递到 Offer 的转化漏斗
  useEffect(() => {
    if (!chartRef.current) return
    const chart = echarts.init(chartRef.current)
    const data = STATUS_ORDER.map((s) => ({ name: STATUS_LABELS[s], value: funnel[s] ?? 0 }))
    chart.setOption({
      tooltip: { trigger: 'item' },
      series: [
        {
          type: 'funnel',
          left: '10%',
          top: 10,
          bottom: 10,
          width: '80%',
          minSize: '20%',
          maxSize: '100%',
          sort: 'none',
          gap: 4,
          label: { show: true, position: 'inside', fontSize: 13, color: '#fff', formatter: '{b} {c}' },
          data,
        },
      ],
      color: ['#2563eb', '#d97706', '#7c3aed', '#7c3aed', '#db2777', '#16a34a'],
    })
    const onResize = () => chart.resize()
    window.addEventListener('resize', onResize)
    return () => {
      window.removeEventListener('resize', onResize)
      chart.dispose()
    }
  }, [funnel])

  const addApp = async () => {
    if (!company || !position) return
    try {
      await http.post('/applications', { company, position })
      setCompany('')
      setPosition('')
      await refreshAll()
    } catch (e) {
      setErr(errMsg(e))
    }
  }

  const advance = async (id: number, status: string) => {
    try {
      await http.patch(`/applications/${id}`, { status })
      await refreshAll()
    } catch (e) {
      setErr(errMsg(e))
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-semibold">求职看板</h2>
        <p className="muted mt-1 text-sm">全流程投递追踪：状态机约束流转顺序，漏斗看转化（F7）</p>
      </div>

      {err && <div className="rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700 dark:bg-red-950 dark:text-red-300">{err}</div>}

      <div className="grid gap-6 lg:grid-cols-[1fr_320px]">
        {/* 投递列表 */}
        <div className="card">
          <h3 className="mb-4 text-sm font-medium">投递记录（{applications.length}）</h3>
          {applications.length === 0 ? (
            <p className="muted py-10 text-center text-sm">暂无投递，从右侧添加第一条</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead>
                  <tr className="border-b border-slate-200 dark:border-slate-700">
                    <th className="th">公司 / 岗位</th>
                    <th className="th">当前状态</th>
                    <th className="th">流转</th>
                    <th className="th">下一步</th>
                  </tr>
                </thead>
                <tbody>
                  {applications.map((a) => (
                    <tr key={a.id} className="border-b border-slate-100 dark:border-slate-800">
                      <td className="td">
                        <div className="font-medium">{a.position}</div>
                        <div className="muted text-xs">{a.company}</div>
                      </td>
                      <td className="td"><StatusBadge status={a.status} label={a.status_label} /></td>
                      <td className="td">
                        <select
                          className="input !w-28 !py-1 text-xs"
                          value={a.status}
                          onChange={(e) => advance(a.id, e.target.value)}
                        >
                          {Object.entries(STATUS_LABELS).map(([k, v]) => (
                            <option key={k} value={k}>{v}</option>
                          ))}
                          <option value="rejected">已拒绝</option>
                        </select>
                      </td>
                      <td className="td muted text-xs">{a.next_action || '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {/* 右侧：新增 + 漏斗 */}
        <div className="space-y-6">
          <div className="card space-y-3">
            <h3 className="text-sm font-medium">新增投递</h3>
            <input className="input" placeholder="公司" value={company} onChange={(e) => setCompany(e.target.value)} />
            <input className="input" placeholder="岗位" value={position} onChange={(e) => setPosition(e.target.value)} />
            <button className="btn-primary w-full" onClick={addApp}>添加</button>
          </div>
          <div className="card">
            <h3 className="mb-3 text-sm font-medium">转化漏斗</h3>
            <div ref={chartRef} style={{ height: 260 }} />
          </div>
        </div>
      </div>
    </div>
  )
}
