/**
 * 通用防抖工具函数
 * 用于滑块拖动等高频交互场景，避免过度触发计算与图表重绘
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
