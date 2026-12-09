<template>
  <section class="app-panel" data-testid="rectify-applications" data-module-panel="rectify-applications">
    <header class="panel-head">
      <div>
        <h3>整改申请与受理回执</h3>
        <p class="panel-hint">
          按验收编号核对发起的整改申请；受理回执只有一个结论。报告恢复只回读进展，不受理申请。
        </p>
      </div>
      <div class="panel-actions">
        <span class="panel-summary">
          在途 <strong>{{ pendingCount }}</strong> · 已受理 <strong class="ok">{{ acceptedCount }}</strong>
          · 已拒绝 <strong class="bad">{{ rejectedCount }}</strong>
        </span>
        <button class="btn" type="button" data-testid="refresh-applications" @click="refresh">
          刷新申请进展
        </button>
      </div>
    </header>

    <p v-if="loadError" class="panel-error" data-testid="applications-error">{{ loadError }}</p>

    <div class="table-scroll">
      <table class="data-table application-table">
        <thead>
          <tr>
            <th>申请编号</th>
            <th>验收编号</th>
            <th>工序名称</th>
            <th>整改事项</th>
            <th>责任班组</th>
            <th>受理状态 / 回执结论</th>
            <th>回执编号</th>
            <th>关联整改记录</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="app in applications"
            :key="app.申请编号"
            :data-testid="`application-row-${app.申请编号}`"
            :data-验收编号="app.验收编号"
            :data-status="app.申请状态"
            :class="rowClass(app)"
          >
            <td class="mono">{{ app.申请编号 }}</td>
            <td><strong class="inspection-no">{{ app.验收编号 }}</strong></td>
            <td>{{ app.工序名称 || '—' }}</td>
            <td class="item-cell">{{ app.整改事项 }}</td>
            <td>{{ app.责任班组 }}</td>
            <td>
              <span class="badge" :class="badgeClass(app)">{{ app.申请状态 }}</span>
              <div v-if="app.回执消息" class="receipt-msg">{{ app.回执消息 }}</div>
            </td>
            <td class="mono">{{ app.回执编号 || '—' }}</td>
            <td>
              <span v-if="app.整改登记编号" class="rectify-link-text">
                {{ app.整改登记编号 }}
                <small v-if="app.rectify_id">#{{ app.rectify_id }} · 验收编号 {{ app.验收编号 }}</small>
              </span>
              <span v-else-if="app.受理结论 === '已拒绝'" class="bad-text">不生成整改</span>
              <span v-else class="muted">待受理</span>
            </td>
            <td class="row-actions">
              <button
                v-if="app.申请状态 === '受理中'"
                class="btn small primary"
                type="button"
                :data-testid="`receipt-${app.申请编号}`"
                @click="openReceipt(app)"
              >
                送达受理回执
              </button>
              <button
                v-if="app.受理结论 === '已受理' && !app.rectify_id"
                class="btn small"
                type="button"
                :data-testid="`continue-${app.申请编号}`"
                :disabled="busyNo === app.申请编号"
                @click="continueApp(app)"
              >
                凭原申请继续办理
              </button>
              <button
                v-if="app.rectify_id"
                class="link"
                type="button"
                :data-testid="`view-rectify-${app.申请编号}`"
                @click="filterByNumber(app.验收编号)"
              >
                按验收编号查看整改
              </button>
              <details class="history-details">
                <summary>办理轨迹</summary>
                <ul>
                  <li v-for="(h, i) in app.history || []" :key="i">
                    <span class="muted">{{ h.at }}</span> {{ h.event }}
                    <template v-if="h.detail">（{{ h.detail }}）</template>
                  </li>
                </ul>
              </details>
            </td>
          </tr>
          <tr v-if="!applications.length">
            <td colspan="9" class="empty-state">
              暂无整改申请；在「工序验收」页对已确认不通过的验收（如 JY-21）点击「发起整改」。
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- 受理回执送达：外部受理渠道的模拟入口，结论唯一 -->
    <div v-if="receiptTarget" class="modal-backdrop" data-testid="receipt-modal">
      <form class="modal receipt-modal" @submit.prevent="submitAccept">
        <h3>送达受理回执</h3>
        <p class="receipt-context">
          申请 <strong class="mono">{{ receiptTarget.申请编号 }}</strong> ·
          验收编号 <strong class="inspection-no">{{ receiptTarget.验收编号 }}</strong> ·
          {{ receiptTarget.工序名称 }}
        </p>
        <label class="create-field">
          <span>回执说明（可选）</span>
          <input v-model="receiptMessage" data-testid="receipt-message" placeholder="例如：资料齐全，予以受理 / 整改方案不符，拒绝受理" />
        </label>
        <p class="receipt-warn">回执送达后结论唯一，重复送达不会改变结论；报告恢复不会代为受理。</p>
        <div class="page-actions receipt-actions">
          <button class="btn" type="button" data-testid="receipt-cancel" @click="closeReceipt">取消</button>
          <button
            class="btn danger"
            type="button"
            data-testid="receipt-reject"
            :disabled="submitting"
            @click="submitReceipt('已拒绝')"
          >
            登记为已拒绝
          </button>
          <button
            class="btn primary"
            type="submit"
            data-testid="receipt-accept"
            :disabled="submitting"
          >
            登记为已受理
          </button>
        </div>
      </form>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import {
  continueApplication,
  deliverApplicationReceipt,
  listRectifyApplications,
  type RectifyApplication,
} from '@/api/backend-service'

const emit = defineEmits<{ (e: 'changed'): void }>()

const applications = ref<RectifyApplication[]>([])
const loadError = ref('')
const busyNo = ref('')
const submitting = ref(false)
const receiptTarget = ref<RectifyApplication | null>(null)
const receiptMessage = ref('')
let timer: number | undefined
let requestSeq = 0

const pendingCount = computed(() => applications.value.filter((a) => a.申请状态 === '受理中').length)
const acceptedCount = computed(() => applications.value.filter((a) => a.受理结论 === '已受理').length)
const rejectedCount = computed(() => applications.value.filter((a) => a.受理结论 === '已拒绝').length)

function badgeClass(app: RectifyApplication) {
  if (app.受理结论 === '已受理') return 'badge-ok'
  if (app.受理结论 === '已拒绝') return 'badge-bad'
  return 'badge-pending'
}

function rowClass(app: RectifyApplication) {
  if (app.受理结论 === '已受理') return 'row-accepted'
  if (app.受理结论 === '已拒绝') return 'row-rejected'
  return 'row-pending'
}

async function refresh() {
  const seq = ++requestSeq
  try {
    const result = await listRectifyApplications()
    if (seq !== requestSeq) return
    applications.value = result.items
    loadError.value = ''
  } catch (e: any) {
    if (seq === requestSeq) loadError.value = e?.message || '整改申请读取失败'
  }
}

function openReceipt(app: RectifyApplication) {
  receiptTarget.value = app
  receiptMessage.value = ''
}

function closeReceipt() {
  receiptTarget.value = null
  receiptMessage.value = ''
}

async function submitReceipt(conclusion: '已受理' | '已拒绝') {
  if (!receiptTarget.value || submitting.value) return
  submitting.value = true
  try {
    const result = await deliverApplicationReceipt(
      receiptTarget.value.申请编号,
      conclusion,
      receiptMessage.value || undefined,
    )
    if (!result.ok) throw new Error(result.message)
    closeReceipt()
    await refresh()
    // 已受理时后端已开立整改记录，通知外层工作台刷新整改表。
    emit('changed')
  } catch (e: any) {
    loadError.value = e?.message || '回执送达失败'
  } finally {
    submitting.value = false
  }
}

function submitAccept() {
  void submitReceipt('已受理')
}

async function continueApp(app: RectifyApplication) {
  busyNo.value = app.申请编号
  try {
    const result = await continueApplication(app.申请编号)
    if (!result.ok) throw new Error(result.message)
    await refresh()
    emit('changed')
  } catch (e: any) {
    loadError.value = e?.message || '凭原申请办理失败'
  } finally {
    busyNo.value = ''
  }
}

function filterByNumber(no: string) {
  // 通知外层整改工作台把「验收编号」过滤条件设为该编号并重新查询。
  window.dispatchEvent(new CustomEvent('rectify:filter-by-number', { detail: no }))
}

onMounted(() => {
  void refresh()
  timer = window.setInterval(() => {
    // 回执可能由外部渠道送达，工作台定时核对在途申请进展。
    if (!receiptTarget.value) void refresh()
  }, 2000)
})

onUnmounted(() => {
  if (timer !== undefined) window.clearInterval(timer)
})

defineExpose({ refresh })
</script>

<style scoped>
.app-panel {
  margin: 18px 0;
  background: #fff;
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 14px 16px;
}
.panel-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 10px;
}
.panel-head h3 { margin: 0 0 4px; font-size: 16px; }
.panel-hint { margin: 0; font-size: 12px; color: var(--muted); max-width: 640px; line-height: 1.6; }
.panel-actions { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.panel-summary { font-size: 12px; color: var(--muted); }
.panel-summary .ok { color: #15803d; }
.panel-summary .bad { color: #b42318; }
.panel-error {
  background: #fef0f0; border: 1px solid #f5c6cb; color: #b42318;
  border-radius: 6px; padding: 8px 12px; font-size: 13px; margin: 0 0 10px;
}
.application-table td { vertical-align: top; font-size: 12.5px; }
.mono { font-family: 'IBM Plex Mono', ui-monospace, monospace; white-space: nowrap; }
.inspection-no { color: #175849; font-family: 'IBM Plex Mono', ui-monospace, monospace; }
.item-cell { min-width: 180px; max-width: 260px; }
.muted { color: var(--muted); }
.bad-text { color: #b42318; font-size: 12px; }
.badge { display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 12px; white-space: nowrap; }
.badge-pending { background: #fff7e6; color: #b45309; border: 1px solid #f0d9a8; }
.badge-ok { background: #ecfdf3; color: #15803d; border: 1px solid #abefc6; }
.badge-bad { background: #fef3f2; color: #b42318; border: 1px solid #fecdca; }
.receipt-msg { margin-top: 4px; font-size: 11.5px; color: var(--muted); max-width: 220px; }
.rectify-link-text { font-size: 12.5px; }
.rectify-link-text small { display: block; color: var(--muted); }
.row-accepted { background: #f6fef9; }
.row-rejected { background: #fff8f7; }
.row-pending { background: #fffdf5; }
.btn.small { min-height: 32px; padding: 4px 10px; font-size: 12.5px; }
.btn.danger { background: #b42318; border-color: #b42318; color: #fff; }
.history-details { margin-top: 4px; font-size: 12px; }
.history-details summary { cursor: pointer; color: var(--brand); }
.history-details ul { margin: 6px 0 0; padding-left: 18px; color: #475569; line-height: 1.7; }
.receipt-modal { width: min(520px, 100%); }
.receipt-context { font-size: 13px; line-height: 1.7; color: #334155; }
.receipt-warn { font-size: 12px; color: #b45309; background: #fff7e6; border-radius: 6px; padding: 8px 10px; }
.receipt-actions { justify-content: flex-end; }
</style>
