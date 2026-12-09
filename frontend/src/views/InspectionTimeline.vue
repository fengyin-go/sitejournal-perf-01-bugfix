<template>
  <section class="page inspection-page" data-module="inspection">
    <header class="page-head">
      <div>
        <h2>{{ meta.name }}</h2>
        <p class="page-desc">工序验收时间线视图，按验收日期排列；主记录即时呈现，质量安全报告延迟或失败都不阻塞验收办理。</p>
      </div>
      <div class="page-actions">
        <button class="btn primary" data-testid="open-create-inspection" type="button" @click="openCreate">登记{{ meta.entity }}</button>
      </div>
    </header>

    <div class="stat-row">
      <article class="stat-card" v-for="stat in stats" :key="stat.label">
        <span class="stat-label">{{ stat.label }}</span>
        <strong class="stat-value">{{ stat.value }}</strong>
      </article>
    </div>

    <!-- 主记录加载失败才在这里报错；质量安全报告的问题走独立的非阻塞提示 -->
    <p v-if="errorMessage" class="main-error" data-testid="inspection-main-error">{{ errorMessage }}
      <button class="link" type="button" @click="loadMain">重试加载验收记录</button>
    </p>

    <!-- 时间线：主记录一返回就渲染，不等待质量安全报告 -->
    <div class="timeline-wrap" data-testid="inspection-timeline">
      <div v-for="item in timelineItems" :key="item.id"
           class="timeline-row"
           :data-testid="`timeline-row-${item.id}`"
           :data-验收编号="item.编号"
           :data-status="item.status">
        <div class="timeline-label">
          <strong>{{ item.工序名称 }}</strong>
          <br />
          <span class="timeline-no" :data-testid="`timeline-no-${item.id}`">{{ item.编号 }}</span>
          <br />
          <small style="color: var(--muted)">{{ item.验收日期 }}</small>
          <span v-if="item.application" class="app-badge" :class="appBadgeClass(item.application)"
                :data-testid="`timeline-app-${item.id}`"
                :title="`整改申请 ${item.application.申请编号}：${item.application.申请状态}`">
            整改申请·{{ item.application.申请状态 }}
          </span>
        </div>
        <div class="timeline-track">
          <div class="timeline-bar"
               :class="'status-' + item.statusClass"
               :style="{ left: item.left + '%', width: item.width + '%' }"
               :title="item.验收结果">
            {{ item.验收结果 }}
          </div>
        </div>
        <div class="timeline-result" :style="{ color: item.resultColor }">
          <span v-if="item.hasRectify" style="color: #e74c3c;" title="有关联整改">&#9888;</span>
          {{ item.resultText }}
        </div>
        <div class="timeline-actions">
          <button v-if="item.canStartRectify"
                  class="btn small danger-outline"
                  type="button"
                  :data-testid="`start-rectify-${item.id}`"
                  @click="openRectify(item.row)">发起整改</button>
          <button v-for="act in meta.actions" :key="act"
                  class="link timeline-action"
                  type="button"
                  :data-testid="`timeline-action-${item.id}-${act}`"
                  @click="runAction(act, item.row)">{{ act }}</button>
        </div>
      </div>
      <div v-if="mainLoading && !timelineItems.length" class="empty-state" style="padding: 40px; text-align: center;"
           data-testid="timeline-loading">
        验收记录加载中…
      </div>
      <div v-else-if="!timelineItems.length" class="empty-state" style="padding: 40px; text-align: center;">
        暂无验收记录，请先登记工序验收
      </div>
    </div>

    <!-- 质量安全报告：独立加载，延迟/失败均不影响上面的验收时间线 -->
    <div class="safety-slot">
      <div v-if="safetyState === 'loading'" class="safety-banner safety-loading" data-testid="safety-loading">
        <span class="spinner" aria-hidden="true"></span>
        质量安全报告送达中，验收记录与办理操作不受影响…
      </div>
      <div v-else-if="safetyState === 'error'" class="safety-banner safety-error" data-testid="safety-error">
        <span>质量安全报告暂时加载失败：{{ safetyError }}。验收记录仍可正常办理。</span>
        <button class="btn small" type="button" data-testid="retry-safety" @click="loadSafety">重新加载质量安全报告</button>
      </div>
    </div>

    <!-- 质量安全联动（报告到达后呈现） -->
    <section v-if="safetyData" class="overview-section" data-testid="safety-section">
      <header class="safety-head">
        <h3>质量安全联动</h3>
        <button class="btn small" type="button" data-testid="reload-safety" @click="loadSafety">刷新报告</button>
      </header>
      <div class="stat-row">
        <article class="stat-card stat-warn">
          <span class="stat-label">未通过验收</span>
          <strong class="stat-value">{{ safetyData.未通过验收数 }}</strong>
        </article>
        <article class="stat-card stat-warn">
          <span class="stat-label">未关闭整改</span>
          <strong class="stat-value">{{ safetyData.未关闭整改 }}</strong>
        </article>
        <article class="stat-card">
          <span class="stat-label">在途整改申请</span>
          <strong class="stat-value">{{ safetyData.在途申请数 ?? 0 }}</strong>
        </article>
      </div>
      <div v-if="safetyData.验收整改联动?.length" class="table-scroll"><table class="data-table">
        <thead><tr><th>验收编号</th><th>工序名称</th><th>验收结果</th><th>关联整改</th><th>整改已确认</th></tr></thead>
        <tbody>
          <tr v-for="item in safetyData.验收整改联动" :key="item.验收ID"
              :data-testid="`safety-link-${item.验收ID}`"
              :style="{ backgroundColor: item.整改已确认 ? '#f0fef0' : '#fef0f0' }">
            <td class="mono">{{ item.验收编号 || '—' }}</td>
            <td>{{ item.工序名称 }}</td>
            <td>{{ item.验收结果 }}</td>
            <td>{{ item.关联整改 }}<span v-if="item.关联整改编号?.length">（{{ item.关联整改编号.join('、') }}）</span></td>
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
          <tr v-for="row in rows" :key="row.id" :data-testid="`inspection-table-row-${row.id}`">
            <td v-for="col in meta.fields" :key="col">{{ row[col] ?? '—' }}</td>
            <td>{{ row.status }}</td>
            <td class="row-actions">
              <button v-for="act in meta.actions" :key="act" class="link"
                      :data-testid="`table-action-${row.id}-${act}`"
                      @click="runAction(act, row)">{{ act }}</button>
            </td>
          </tr>
        </tbody>
      </table></div>
    </details>

    <!-- 登记验收 -->
    <div v-if="showCreate" class="modal-backdrop">
      <form class="modal" @submit.prevent="submitCreate">
        <h3>登记{{ meta.entity }}</h3>
        <label v-for="field in meta.fields" :key="field" class="create-field">
          <span>{{ field }}</span>
          <input v-model="createValues[field]" :data-testid="`create-inspection-${field}`" required />
        </label>
        <div class="page-actions">
          <button class="btn" type="button" @click="showCreate = false">取消</button>
          <button class="btn primary" type="submit" :disabled="creating">确认登记</button>
        </div>
      </form>
    </div>

    <!-- 发起整改申请（严格携带验收编号） -->
    <div v-if="rectifyTarget" class="modal-backdrop" data-testid="rectify-modal">
      <form class="modal" @submit.prevent="submitRectify">
        <h3>发起整改</h3>
        <p class="rectify-context">
          来源验收：<strong class="inspection-no">{{ rectifyTarget['登记编号'] }}</strong>
          （{{ rectifyTarget['工序名称'] }} · {{ rectifyTarget['验收结果'] }}）。
          申请将按该验收编号关联，不会串到同名的其他编号工序。
        </p>
        <label class="create-field">
          <span>验收编号</span>
          <input :value="String(rectifyTarget['登记编号'] ?? '')" data-testid="rectify-验收编号" disabled />
        </label>
        <label class="create-field">
          <span>整改事项</span>
          <input v-model="rectifyForm.整改事项" data-testid="rectify-整改事项" required />
        </label>
        <label class="create-field">
          <span>责任班组</span>
          <input v-model="rectifyForm.责任班组" data-testid="rectify-责任班组" required />
        </label>
        <label class="create-field">
          <span>整改期限</span>
          <input v-model="rectifyForm.整改期限" data-testid="rectify-整改期限" required />
        </label>

        <div v-if="rectifyResult" class="rectify-result" :class="rectifyResult.ok ? 'ok' : 'bad'"
             data-testid="rectify-result">
          <p>{{ rectifyResult.message }}</p>
          <template v-if="rectifyResult.application">
            <p>申请编号：<strong class="mono">{{ rectifyResult.application.申请编号 }}</strong> ·
              受理状态：<strong>{{ rectifyResult.application.申请状态 }}</strong></p>
            <p class="muted">可在左侧导航「整改记录」工作台按验收编号 {{ rectifyTarget['登记编号'] }} 核对本次申请与回执。</p>
          </template>
        </div>

        <div class="page-actions">
          <button class="btn" type="button" data-testid="rectify-cancel" @click="closeRectify">
            {{ rectifyResult ? '关闭' : '取消' }}
          </button>
          <button v-if="!rectifyResult" class="btn primary" type="submit"
                  data-testid="submit-rectify" :disabled="rectifySubmitting">
            {{ rectifySubmitting ? '提交中…' : '提交整改申请' }}
          </button>
        </div>
      </form>
    </div>

    <footer class="page-foot">
      <span data-testid="inspection-count">{{ rows.length }} 条验收记录</span>
      <span v-if="errorMessage" class="error-text">{{ errorMessage }}</span>
    </footer>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import {
  createEntry,
  listEntries,
  moduleMeta,
  runAction as applyAction,
  loadSafetyQuality,
  listRectifyApplications,
  createRectifyApplication,
  type RectifyApplication,
} from '@/api/backend-service'
import type { EntryRow } from '@/data/types'

const meta = moduleMeta('inspection')
const rows = ref<EntryRow[]>([])
const errorMessage = ref('')
const mainLoading = ref(true)
const showCreate = ref(false)
const creating = ref(false)
const createValues = ref<Record<string, string>>({})

// 质量安全报告与整改申请都是辅助数据：各自独立加载、独立容错，绝不阻塞主记录。
const safetyData = ref<any>(null)
const safetyState = ref<'loading' | 'ok' | 'error'>('loading')
const safetyError = ref('')
const applications = ref<RectifyApplication[]>([])

const rectifyTarget = ref<EntryRow | null>(null)
const rectifyForm = ref({ 整改事项: '', 责任班组: '', 整改期限: '' })
const rectifySubmitting = ref(false)
const rectifyResult = ref<{ ok: boolean; message: string; application?: RectifyApplication } | null>(null)

const stats = computed(() => [
  { label: meta.metrics[0], value: rows.value.length },
  { label: meta.metrics[1], value: rows.value.filter((r) => r.status === meta.statuses[1]).length },
  { label: meta.metrics[2], value: rows.value.filter((r) => r.status === '已确认').length },
])

const appByNo = computed(() => {
  const map = new Map<string, RectifyApplication>()
  for (const app of applications.value) map.set(app.验收编号, app)
  return map
})

function appBadgeClass(app: RectifyApplication) {
  if (app.受理结论 === '已受理') return 'app-badge-ok'
  if (app.受理结论 === '已拒绝') return 'app-badge-bad'
  return 'app-badge-pending'
}

const timelineItems = computed(() => {
  const sorted = [...rows.value].sort((a, b) => {
    const da = String(a['验收日期'] || '')
    const db = String(b['验收日期'] || '')
    return da.localeCompare(db)
  })
  const total = sorted.length || 1
  return sorted.map((r, i) => {
    const result = String(r['验收结果'] || '未检')
    let statusClass = '待执行'
    if (result.includes('不通过')) statusClass = '失败'
    else if (result === '通过') statusClass = '已完成'
    else if (result.includes('撤回')) statusClass = '已撤回'
    else if (result.includes('待')) statusClass = '待执行'
    else statusClass = '运行中'

    const left = (i / total) * 90
    const width = 90 / total
    const no = String(r['登记编号'] || r.id)
    const application = appByNo.value.get(no) ?? null
    const canStartRectify = result.includes('不通过') && r.status === '已确认'

    const resultText = result === '不通过' ? '待整改'
      : result === '通过' ? '已通过'
      : result === '待复核' ? '待复核'
      : result
    const resultColor = result.includes('不通过') ? '#e74c3c'
      : result === '通过' ? '#27ae60'
      : '#b45309'

    const hasRectify = result.includes('不通过')
      // 只按验收编号判断联动：同名的 JY-21 / JY-22 不得因工序名称相同而互相串标。
      || (safetyData.value?.验收整改联动 || []).some(
        (item: any) => String(item.验收编号 ?? '') === no && Number(item.关联整改) > 0,
      )
      || Boolean(application)

    return {
      id: r.id,
      row: r,
      工序名称: r['工序名称'] || r['id'],
      编号: no,
      验收日期: r['验收日期'] || '',
      验收结果: result,
      status: String(r.status || ''),
      statusClass,
      left: Math.max(1, left),
      width: Math.max(4, width),
      hasRectify,
      application,
      canStartRectify,
      resultText,
      resultColor,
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
    await loadMain()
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
    await loadMain()
    await loadApplications()
  } catch (e: any) {
    errorMessage.value = e.message
  }
}

function openRectify(row: EntryRow) {
  rectifyTarget.value = row
  const today = new Date()
  const deadline = new Date(today.getTime() + 3 * 24 * 60 * 60 * 1000)
  rectifyForm.value = {
    整改事项: `${row['工序名称'] || ''}（${row['登记编号'] || row.id}）验收不通过整改`,
    责任班组: '防水班组',
    整改期限: deadline.toISOString().slice(0, 10),
  }
  rectifyResult.value = null
}

function closeRectify() {
  rectifyTarget.value = null
  rectifyResult.value = null
}

async function submitRectify() {
  if (!rectifyTarget.value || rectifySubmitting.value) return
  rectifySubmitting.value = true
  try {
    const result = await createRectifyApplication({
      验收编号: String(rectifyTarget.value['登记编号'] ?? ''),
      验收ID: Number(rectifyTarget.value.id),
      整改事项: rectifyForm.value.整改事项,
      责任班组: rectifyForm.value.责任班组,
      整改期限: rectifyForm.value.整改期限,
      负责人: String(rectifyTarget.value['负责人'] ?? '刘监理'),
    })
    if (!result.ok) throw new Error(result.message)
    rectifyResult.value = {
      ok: true,
      message: result.message || '整改申请已提交，等待受理回执',
      application: result.application,
    }
    await loadApplications()
  } catch (e: any) {
    rectifyResult.value = { ok: false, message: e?.message || '整改申请发起失败' }
  } finally {
    rectifySubmitting.value = false
  }
}

// 主记录：页面渲染的唯一关键路径，先于一切辅助数据完成。
async function loadMain() {
  mainLoading.value = true
  errorMessage.value = ''
  try {
    const payload = await listEntries(meta.key)
    rows.value = payload.items
  } catch (e: any) {
    errorMessage.value = e?.message || '工序验收记录读取失败'
  } finally {
    mainLoading.value = false
  }
}

// 质量安全报告：独立请求，慢/失败都不阻塞时间线。
async function loadSafety() {
  safetyState.value = 'loading'
  safetyError.value = ''
  try {
    safetyData.value = await loadSafetyQuality()
    safetyState.value = 'ok'
  } catch (e: any) {
    safetyState.value = 'error'
    safetyError.value = e?.message || '质量安全状态读取失败'
  }
}

async function loadApplications() {
  try {
    const result = await listRectifyApplications()
    applications.value = result.items
  } catch {
    // 申请徽标是辅助信息，失败时静默，不影响验收页面。
  }
}

onMounted(() => {
  // 三个请求并发发出，但 rows 只依赖主记录请求，返回即可渲染。
  void loadMain()
  void loadSafety()
  void loadApplications()
})
</script>

<style scoped>
.main-error {
  background: #fef0f0; border: 1px solid #f5c6cb; color: #b42318;
  border-radius: 8px; padding: 10px 14px; font-size: 13px; display: flex; gap: 12px; align-items: center;
}
.timeline-row { flex-wrap: wrap; gap: 6px 10px; }
.timeline-label { width: 188px; }
.timeline-no {
  font-family: 'IBM Plex Mono', ui-monospace, monospace;
  font-size: 12px; font-weight: 700; color: #175849;
}
.timeline-result { width: 96px; flex-shrink: 0; text-align: right; font-size: 12px; display: flex; gap: 4px; justify-content: flex-end; align-items: center; }
.timeline-actions { width: 236px; flex-shrink: 0; display: flex; flex-wrap: wrap; gap: 4px 10px; justify-content: flex-end; align-items: center; }
.timeline-action { font-size: 12.5px; }
.btn.small { min-height: 30px; padding: 3px 10px; font-size: 12.5px; }
.btn.danger-outline { border-color: #e74c3c; color: #e74c3c; background: #fff; }
.btn.danger-outline:hover { background: #fef0f0; }
.timeline-bar.status-已撤回 { background: #64748b; }
.app-badge {
  display: inline-block; margin-top: 4px; padding: 1px 7px; border-radius: 999px;
  font-size: 11px; line-height: 1.6;
}
.app-badge-pending { background: #fff7e6; color: #b45309; border: 1px solid #f0d9a8; }
.app-badge-ok { background: #ecfdf3; color: #15803d; border: 1px solid #abefc6; }
.app-badge-bad { background: #fef3f2; color: #b42318; border: 1px solid #fecdca; }
.safety-slot { margin: 14px 0 0; }
.safety-banner {
  display: flex; align-items: center; gap: 10px; flex-wrap: wrap;
  border-radius: 8px; padding: 10px 14px; font-size: 13px;
}
.safety-loading { background: #f1f5f9; border: 1px solid var(--border); color: #475569; }
.safety-error { background: #fff7ed; border: 1px solid #fed7aa; color: #9a3412; justify-content: space-between; }
.safety-head { display: flex; justify-content: space-between; align-items: center; }
.spinner {
  width: 14px; height: 14px; border-radius: 50%;
  border: 2px solid #cbd5e1; border-top-color: #175849; animation: spin 0.8s linear infinite;
  display: inline-block;
}
@keyframes spin { to { transform: rotate(360deg); } }
.mono { font-family: 'IBM Plex Mono', ui-monospace, monospace; white-space: nowrap; }
.inspection-no { color: #175849; font-family: 'IBM Plex Mono', ui-monospace, monospace; }
.rectify-context { font-size: 13px; line-height: 1.7; background: #f6f8f5; border-radius: 6px; padding: 8px 10px; }
.rectify-result { border-radius: 8px; padding: 10px 12px; font-size: 13px; margin: 8px 0; line-height: 1.7; }
.rectify-result.ok { background: #ecfdf3; border: 1px solid #abefc6; color: #166534; }
.rectify-result.bad { background: #fef3f2; border: 1px solid #fecdca; color: #b42318; }
.rectify-result p { margin: 2px 0; }
@media (max-width: 1100px) {
  .timeline-actions { width: 100%; justify-content: flex-start; }
  .timeline-result { width: auto; }
}
</style>
