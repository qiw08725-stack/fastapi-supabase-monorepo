import axios from 'axios'

// Backend base URL from the environment, e.g.
//   local:      http://127.0.0.1:8000        (frontend/.env.local)
//   production: https://xxx.onrender.com     (Vercel / CF Pages env vars)
// No trailing slash, no /api suffix: callers pass full paths such as
// '/health' and '/api/items'. Empty value = relative paths, which
// only works locally through the Vite dev proxy (vite.config.js).
const baseURL = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/+$/, '')

const request = axios.create({
  baseURL,
  // 35s: Render/Zeabur free backends sleep when idle and the first
  // request after wake-up can take 30s+. A shorter timeout would
  // report a healthy-but-sleeping backend as down. The UI shows a
  // "waking up" hint while waiting (see HomeView.vue).
  timeout: 35000,
  headers: {
    'Content-Type': 'application/json',
  },
})

function extractDetail(data) {
  // FastAPI error bodies look like { detail: "..." } or, for 422
  // validation errors, { detail: [{ msg: "...", loc: [...] }, ...] }.
  if (!data || typeof data !== 'object') return null
  if (typeof data.detail === 'string') return data.detail
  if (Array.isArray(data.detail)) {
    return data.detail.map((item) => item.msg || JSON.stringify(item)).join('; ')
  }
  return null
}

request.interceptors.response.use(
  (response) => response.data,
  (error) => {
    let message
    if (error.code === 'ECONNABORTED') {
      message =
        '请求超时：后端可能正在冷启动唤醒（免费容器休眠后首次响应较慢），请稍后重试。'
    } else if (error.response) {
      message =
        extractDetail(error.response.data) ||
        `请求失败（HTTP ${error.response.status}）`
    } else {
      message =
        '无法连接后端：请确认后端已启动、VITE_API_BASE_URL 正确，且前端域名已加入后端 ALLOWED_ORIGINS。'
    }
    const normalized = new Error(message)
    normalized.status = error.response?.status ?? null
    normalized.cause = error
    return Promise.reject(normalized)
  },
)

export default request
