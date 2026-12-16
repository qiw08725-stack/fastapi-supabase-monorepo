<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import {
  checkDatabaseHealth,
  checkHealth,
  createItem,
  deleteItem,
  listItems,
  patchItem,
} from '../api/items'

// ---- backend status -------------------------------------------------
// 'checking' -> 'online' | 'error'; while checking for more than a few
// seconds the status is shown as "waking up" because free-tier
// backends (Render/Zeabur) cold-start slowly after sleeping.
const backendState = ref('checking')
const databaseState = ref('unknown') // 'unknown' | 'connected' | 'error'
const statusMessage = ref('')
const elapsedSeconds = ref(0)
let elapsedTimer = null

const apiBaseUrl = import.meta.env.VITE_API_BASE_URL || '(本地 Vite 代理)'

const statusLabel = computed(() => {
  if (backendState.value === 'online') return '在线'
  if (backendState.value === 'error') return '异常'
  return elapsedSeconds.value >= 3 ? '唤醒中…' : '检测中…'
})

const statusClass = computed(() => {
  if (backendState.value === 'online') return 'ok'
  if (backendState.value === 'error') return 'bad'
  return 'pending'
})

async function probeBackend() {
  backendState.value = 'checking'
  databaseState.value = 'unknown'
  statusMessage.value = ''
  elapsedSeconds.value = 0
  clearInterval(elapsedTimer)
  elapsedTimer = setInterval(() => {
    elapsedSeconds.value += 1
  }, 1000)
  try {
    await checkHealth()
    backendState.value = 'online'
    statusMessage.value =
      elapsedSeconds.value >= 3
        ? `后端已唤醒（本次耗时约 ${elapsedSeconds.value} 秒，属免费容器冷启动）`
        : '后端响应正常'
    try {
      await checkDatabaseHealth()
      databaseState.value = 'connected'
    } catch {
      databaseState.value = 'error'
    }
  } catch (error) {
    backendState.value = 'error'
    statusMessage.value = error.message
  } finally {
    clearInterval(elapsedTimer)
  }
}

// ---- items CRUD -----------------------------------------------------
const items = ref([])
const listLoading = ref(false)
const listError = ref('')
const form = ref({ name: '', description: '' })
const submitting = ref(false)
const deletingId = ref(null)

async function loadItems() {
  listLoading.value = true
  listError.value = ''
  try {
    items.value = await listItems()
  } catch (error) {
    listError.value = error.message
  } finally {
    listLoading.value = false
  }
}

async function submitItem() {
  const name = form.value.name.trim()
  if (!name || submitting.value) return
  submitting.value = true
  listError.value = ''
  try {
    const created = await createItem({
      name,
      description: form.value.description.trim() || null,
    })
    items.value = [created, ...items.value]
    form.value = { name: '', description: '' }
  } catch (error) {
    listError.value = error.message
  } finally {
    submitting.value = false
  }
}

async function toggleItem(item) {
  try {
    const updated = await patchItem(item.id, { is_done: !item.is_done })
    items.value = items.value.map((it) => (it.id === item.id ? updated : it))
  } catch (error) {
    listError.value = error.message
  }
}

async function removeItem(item) {
  if (deletingId.value !== null) return
  deletingId.value = item.id
  listError.value = ''
  try {
    await deleteItem(item.id)
    items.value = items.value.filter((it) => it.id !== item.id)
  } catch (error) {
    listError.value = error.message
  } finally {
    deletingId.value = null
  }
}

function formatTime(value) {
  if (!value) return ''
  return new Date(value).toLocaleString('zh-CN', { hour12: false })
}

onMounted(async () => {
  await probeBackend()
  if (backendState.value === 'online') {
    await loadItems()
  }
})

onBeforeUnmount(() => clearInterval(elapsedTimer))
</script>

<template>
  <section class="card">
    <div class="status-head">
      <h1>前后端联调</h1>
      <span class="badge" :class="statusClass">
        <span class="dot" />
        后端{{ statusLabel }}
        <template v-if="backendState === 'checking' && elapsedSeconds >= 3">
          （已等待 {{ elapsedSeconds }} 秒）
        </template>
      </span>
    </div>
    <p class="muted">API 地址：<code>{{ apiBaseUrl }}</code></p>
    <p v-if="backendState === 'checking' && elapsedSeconds >= 3" class="hint">
      免费后端休眠后首次唤醒可能需要 30 秒左右，请耐心等待，不要刷新页面。
    </p>
    <p v-if="statusMessage" :class="backendState === 'error' ? 'error' : 'muted'">
      {{ statusMessage }}
    </p>
    <p v-if="backendState === 'online'" class="muted">
      数据库：
      <strong v-if="databaseState === 'connected'" class="text-ok">已连接 Supabase</strong>
      <strong v-else-if="databaseState === 'error'" class="text-bad">
        连接异常（检查 DATABASE_URL）
      </strong>
      <span v-else>检测中…</span>
    </p>
    <button type="button" class="ghost" @click="probeBackend">重新检测</button>
  </section>

  <section class="card">
    <h2>新增数据</h2>
    <form class="form" @submit.prevent="submitItem">
      <input
        v-model="form.name"
        type="text"
        maxlength="120"
        placeholder="名称（必填）"
        required
      />
      <input
        v-model="form.description"
        type="text"
        maxlength="2000"
        placeholder="描述（可选）"
      />
      <button type="submit" :disabled="submitting || !form.name.trim()">
        {{ submitting ? '提交中…' : '添加' }}
      </button>
    </form>
    <p class="muted small">
      添加成功即证明：前端 → FastAPI → Supabase 写入链路通畅；刷新页面后数据仍在，证明读链路也通。
    </p>
  </section>

  <section class="card">
    <div class="status-head">
      <h2>数据列表</h2>
      <button type="button" class="ghost" :disabled="listLoading" @click="loadItems">
        {{ listLoading ? '加载中…' : '刷新' }}
      </button>
    </div>
    <p v-if="listError" class="error">{{ listError }}</p>
    <p v-else-if="listLoading" class="muted">加载中…</p>
    <p v-else-if="items.length === 0" class="muted">
      暂无数据，用上面的表单添加第一条。
    </p>
    <ul v-else class="items">
      <li v-for="item in items" :key="item.id" class="item">
        <label class="item-main">
          <input
            type="checkbox"
            :checked="item.is_done"
            @change="toggleItem(item)"
          />
          <span :class="{ done: item.is_done }">
            <strong>{{ item.name }}</strong>
            <span v-if="item.description" class="muted"> — {{ item.description }}</span>
          </span>
        </label>
        <span class="muted small">{{ formatTime(item.created_at) }}</span>
        <button
          type="button"
          class="danger"
          :disabled="deletingId === item.id"
          @click="removeItem(item)"
        >
          {{ deletingId === item.id ? '删除中…' : '删除' }}
        </button>
      </li>
    </ul>
  </section>
</template>

<style scoped>
.card {
  background: #ffffff;
  border: 1px solid #e5e7eb;
  border-radius: 12px;
  padding: 20px 22px;
  margin-bottom: 18px;
}

h1 {
  font-size: 20px;
  margin: 0;
}

h2 {
  font-size: 16px;
  margin: 0 0 14px;
}

.status-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.status-head h2 {
  margin: 0;
}

.badge {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  font-size: 13px;
  font-weight: 600;
  padding: 5px 12px;
  border-radius: 999px;
}

.badge .dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: currentColor;
}

.badge.ok {
  color: #047857;
  background: #ecfdf5;
}

.badge.pending {
  color: #b45309;
  background: #fffbeb;
}

.badge.bad {
  color: #b91c1c;
  background: #fef2f2;
}

.muted {
  color: #6b7280;
}

.small {
  font-size: 13px;
}

.hint {
  color: #b45309;
  background: #fffbeb;
  border: 1px solid #fde68a;
  border-radius: 8px;
  padding: 10px 12px;
}

.error {
  color: #b91c1c;
}

.text-ok {
  color: #047857;
}

.text-bad {
  color: #b91c1c;
}

code {
  background: #f3f4f6;
  padding: 1px 6px;
  border-radius: 5px;
  font-size: 13px;
}

.form {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

.form input[type='text'] {
  flex: 1 1 200px;
  padding: 9px 12px;
  border: 1px solid #d1d5db;
  border-radius: 8px;
  font-size: 14px;
}

button {
  padding: 9px 18px;
  border: none;
  border-radius: 8px;
  background: #2563eb;
  color: #ffffff;
  font-size: 14px;
  cursor: pointer;
}

button:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}

button.ghost {
  background: #ffffff;
  color: #374151;
  border: 1px solid #d1d5db;
  padding: 6px 14px;
}

button.danger {
  background: #ffffff;
  color: #b91c1c;
  border: 1px solid #fecaca;
  padding: 5px 12px;
  font-size: 13px;
}

.items {
  list-style: none;
  margin: 14px 0 0;
  padding: 0;
}

.item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 11px 2px;
  border-top: 1px solid #f3f4f6;
}

.item-main {
  flex: 1;
  display: flex;
  align-items: center;
  gap: 9px;
  cursor: pointer;
}

.done {
  text-decoration: line-through;
  color: #9ca3af;
}
</style>
