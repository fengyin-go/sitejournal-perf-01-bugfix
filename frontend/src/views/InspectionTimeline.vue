<template>
  <section class="page" data-module="inspection">
    <header class="page-head">
      <div>
        <h2>{{ meta.name }}</h2>
        <p class="page-desc">工序验收时间线视图，按验收日期排列，支持整改变更对比。</p>
      </div>
      <div class="page-actions">
        <button class="btn primary" @click="openCreate">登记{{ meta.entity }}</button>
      </div>
    </header>

    <div class="stat-row">
      <article class="stat-card" v-for="stat in stats" :key="stat.label">
        <span class="stat-label">{{ stat.label }}</span>
        <strong class="stat-value">{{ stat.value }}</strong>
      </article>
    </div>

    <!-- 时间线 -->
    <div class="timeline-wrap">
      <div v-for="item in timelineItems" :key="item.id" class="timeline-row">
        <div class="timeline-label">
          <strong>{{ item.工序名称 }}</strong>
          <br />
          <small style="color: var(--muted)">{{ item.验收日期 }}</small>
        </div>
        <div class="timeline-track">
          <div class="timeline-bar"
               :class="'status-' + item.statusClass"
               :style="{ left: item.left + '%', width: item.width + '%' }"
               :title="item.验收结果">
            {{ item.验收结果 }}
          </div>
        </div>
        <div style="width: 80px; text-align: right; font-size: 12px; display: flex; gap: 4px; justify-content: flex-end;">
          <span v-if="item.hasRectify" style="color: #e74c3c;" title="有关联整改">&#9888;</span>
          <span :style="{ color: item.验收结果 === '不通过' ? '#e74c3c' : '#27ae60' }">
            {{ item.验收结果 === '不通过' ? '待整改' : item.验收结果 === '通过' ? '已通过' : item.验收结果 }}
          </span>
        </div>
      </div>
      <div v-if="!timelineItems.length" class="empty-state" style="padding: 40px; text-align: center;">
        暂无验收记录，请先登记工序验收
      </div>
    </div>

    <!-- 质量安全联动 -->
    <section v-if="safetyData" class="overview-section">
      <h3>质量安全联动</h3>
      <div class="stat-row">
        <article class="stat-card stat-warn">
          <span class="stat-label">未通过验收</span>
          <strong class="stat-value">{{ safetyData.未通过验收数 }}</strong>
        </article>
        <article class="stat-card stat-warn">
          <span class="stat-label">未关闭整改</span>
          <strong class="stat-value">{{ safetyData.未关闭整改 }}</strong>
        </article>
      </div>
      <div v-if="safetyData.验收整改联动?.length" class="table-scroll"><table class="data-table">
        <thead><tr><th>工序名称</th><th>验收结果</th><th>关联整改善</th><th>整改已确认</th></tr></thead>
        <tbody>
          <tr v-for="item in safetyData.验收整改联动" :key="item.验收ID"
              :style="{ backgroundColor: item.整改已确认 ? '#f0fef0' : '#fef0f0' }">
            <td>{{ item.工序名称 }}</td>
            <td>{{ item.验收结果 }}</td>
            <td>{{ item.关联整改 }}</td>
            <td>{{ item.整改已确认 ? '是' : '否' }}</td>
          </tr>
        </tbody>
      </table></div>
    </section>

    <!-- 表格视图 -->
    <details style="margin-top: 16px;">
      <summary style="cursor: pointer; padding: 8px; font-weight: 600;">表格视图</summary>
      <div class="table-scroll"><table class="data-table">
        <thead>
          <tr>
            <th v-for="col in meta.fields" :key="col">{{ col }}</th>
            <th>状态</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in rows" :key="row.id">
            <td v-for="col in meta.fields" :key="col">{{ row[col] ?? '—' }}</td>
            <td>{{ row.status }}</td>
            <td class="row-actions">
              <button v-for="act in meta.actions" :key="act" class="link"
                      @click="runAction(act, row)">{{ act }}</button>
            </td>
          </tr>
        </tbody>
      </table></div>
    </details>

    <div v-if="showCreate" class="modal-backdrop">
      <form class="modal" @submit.prevent="submitCreate">
        <h3>登记{{ meta.entity }}</h3>
        <label v-for="field in meta.fields" :key="field" class="create-field">
          <span>{{ field }}</span>
          <input v-model="createValues[field]" required />
        </label>
        <div class="page-actions">
          <button class="btn" type="button" @click="showCreate = false">取消</button>
          <button class="btn primary" type="submit" :disabled="creating">确认登记</button>
        </div>
      </form>
    </div>

    <footer class="page-foot">
      <span>{{ rows.length }} 条验收记录</span>
      <span v-if="errorMessage" class="error-text">{{ errorMessage }}</span>
    </footer>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { createEntry, listEntries, moduleMeta, runAction as applyAction, loadSafetyQuality } from '@/api/backend-service'
import type { EntryRow } from '@/data/types'

const meta = moduleMeta('inspection')
const rows = ref<EntryRow[]>([])
const errorMessage = ref('')
const showCreate = ref(false)
const creating = ref(false)
const createValues = ref<Record<string, string>>({})
const safetyData = ref<any>(null)

const stats = computed(() => [
  { label: meta.metrics[0], value: rows.value.length },
  { label: meta.metrics[1], value: rows.value.filter((r) => r.status === meta.statuses[1]).length },
  { label: meta.metrics[2], value: rows.value.filter((r) => r.status === '已确认').length },
])

const timelineItems = computed(() => {
  const sorted = [...rows.value].sort((a, b) => {
    const da = String(a['验收日期'] || '')
    const db = String(b['验收日期'] || '')
    return da.localeCompare(db)
  })
  return sorted.map((r, i) => {
    const result = String(r['验收结果'] || '未检')
    let statusClass = '待执行'
    if (result === '通过') statusClass = '已完成'
    else if (result === '不通过') statusClass = '失败'
    else if (result === '待检') statusClass = '待执行'
    else statusClass = '运行中'

    // Use the position in the timeline based on string comparison
    // Simple position calculation: evenly distribute
    const total = sorted.length || 1
    const left = (i / total) * 90
    const width = 90 / total

    // Check if related to rectify
    const hasRectify = result === '不通过' || (safetyData.value?.验收整改联动 || []).some(
      (item: any) => item.工序名称 === r['工序名称']
    )

    return {
      id: r.id,
      工序名称: r['工序名称'] || r['id'],
      验收日期: r['验收日期'] || '',
      验收结果: result,
      statusClass,
      left: Math.max(1, left),
      width: Math.max(4, width),
      hasRectify,
    }
  })
})

function openCreate() {
  createValues.value = Object.fromEntries(meta.fields.map((f) => [f, '']))
  showCreate.value = true
}

async function submitCreate() {
  creating.value = true
  errorMessage.value = ''
  try {
    const result = await createEntry(meta.key, createValues.value)
    if (!result.ok) throw new Error(result.message)
    showCreate.value = false
    await reload()
  } catch (e: any) {
    errorMessage.value = e.message
  } finally {
    creating.value = false
  }
}

async function runAction(action: string, row: EntryRow) {
  errorMessage.value = ''
  try {
    const result = await applyAction(meta.key, Number(row.id), action)
    if (!result.ok) throw new Error(result.message)
    await reload()
  } catch (e: any) {
    errorMessage.value = e.message
  }
}

async function reload() {
  errorMessage.value = ''
  try {
    const [payload, safety] = await Promise.all([
      listEntries(meta.key),
      loadSafetyQuality(),
    ])
    rows.value = payload.items
    safetyData.value = safety
  } catch (e: any) {
    errorMessage.value = e.message
  }
}

onMounted(reload)
</script>