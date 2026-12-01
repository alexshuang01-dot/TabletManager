import axios from 'axios'
import { ElMessage } from 'element-plus'
import type { Employee } from './types'

const TOKEN_KEY = 'tm_token'
const USER_KEY = 'tm_user'

export const auth = {
  get token() { return localStorage.getItem(TOKEN_KEY) },
  get user(): Employee | null {
    const raw = localStorage.getItem(USER_KEY)
    return raw ? JSON.parse(raw) : null
  },
  save(token: string, user: Employee) {
    localStorage.setItem(TOKEN_KEY, token)
    localStorage.setItem(USER_KEY, JSON.stringify(user))
  },
  clear() {
    localStorage.removeItem(TOKEN_KEY)
    localStorage.removeItem(USER_KEY)
  },
}

export const http = axios.create({ baseURL: '/api' })

http.interceptors.request.use((config) => {
  if (auth.token) config.headers.Authorization = `Bearer ${auth.token}`
  return config
})

http.interceptors.response.use(
  (r) => r,
  (err) => {
    const status = err.response?.status
    let detail = err.response?.data?.detail
    if (Array.isArray(detail)) detail = detail.map((d: { msg: string }) => d.msg).join('; ')
    if (status === 401) {
      auth.clear()
      if (location.pathname !== '/login') location.href = '/login'
    }
    ElMessage.error(detail || err.message || '请求失败')
    return Promise.reject(err)
  },
)
