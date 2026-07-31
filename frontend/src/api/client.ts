import axios from 'axios'

/** 统一错误体（与后端 {code, message, detail} 契约一致） */
export interface ApiErrorBody {
  code: string
  message: string
  detail?: Record<string, unknown>
}

export class ApiError extends Error {
  code: string
  status: number

  constructor(status: number, body: ApiErrorBody) {
    super(body.message || body.code || '请求失败')
    this.code = body.code || 'UNKNOWN'
    this.status = status
  }
}

/** MVP 无登录：前端生成持久化 user_id，随请求头发送 */
export function getUserId(): string {
  let uid = localStorage.getItem('jh-user-id')
  if (!uid) {
    uid = crypto.randomUUID()
    localStorage.setItem('jh-user-id', uid)
  }
  return uid
}

export const http = axios.create({
  baseURL: '/api',
  timeout: 120_000,
  headers: { 'X-User-Id': getUserId() },
})

http.interceptors.response.use(
  (resp) => resp,
  (error) => {
    const status = error.response?.status ?? 0
    const body: ApiErrorBody = error.response?.data ?? { code: 'NETWORK', message: '网络异常，请稍后重试' }
    return Promise.reject(new ApiError(status, body))
  },
)

export function errMsg(e: unknown): string {
  return e instanceof ApiError ? e.message : e instanceof Error ? e.message : '未知错误'
}
