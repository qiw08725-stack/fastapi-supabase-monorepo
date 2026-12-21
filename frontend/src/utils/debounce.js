/**
 * 通用防抖工具函数
 * 用于滑块拖动等高频交互场景，避免过度触发较重的图表重绘
 *
 * @param {Function} fn - 目标函数
 * @param {number} delay - 延迟毫秒数（默认 150ms）
 * @returns {Function} 带 cancel 方法的防抖包装函数
 */
export function debounce(fn, delay = 150) {
  let timer = null

  const debounced = function (...args) {
    if (timer !== null) {
      clearTimeout(timer)
    }
    timer = setTimeout(() => {
      timer = null
      fn.apply(this, args)
    }, delay)
  }

  debounced.cancel = () => {
    if (timer !== null) {
      clearTimeout(timer)
      timer = null
    }
  }

  return debounced
}

/**
 * 通用节流工具函数（支持 leading + trailing）
 * 用于滑块拖动或连续播放时高频同步 Three.js DataTexture，保持画面跟手
 *
 * @param {Function} fn - 目标函数
 * @param {number} wait - 最小执行间隔毫秒数（默认 40ms）
 * @returns {Function} 带 cancel 与 flush 方法的节流包装函数
 */
export function throttle(fn, wait = 40) {
  let lastCallTime = 0
  let timer = null
  let lastArgs = null
  let lastThis = null

  const invoke = () => {
    lastCallTime = Date.now()
    timer = null
    const args = lastArgs
    const ctx = lastThis
    lastArgs = null
    lastThis = null
    fn.apply(ctx, args || [])
  }

  const throttled = function (...args) {
    const now = Date.now()
    const remaining = wait - (now - lastCallTime)
    lastArgs = args
    lastThis = this

    if (remaining <= 0 || remaining > wait) {
      if (timer !== null) {
        clearTimeout(timer)
        timer = null
      }
      invoke()
    } else if (timer === null) {
      timer = setTimeout(invoke, remaining)
    }
  }

  throttled.cancel = () => {
    if (timer !== null) {
      clearTimeout(timer)
      timer = null
    }
    lastArgs = null
    lastThis = null
  }

  throttled.flush = () => {
    if (timer !== null) {
      clearTimeout(timer)
      invoke()
    }
  }

  return throttled
}
