<template>
  <section class="page" data-module="milestone">
    <header class="page-head">
      <div>
        <h2>{{ meta.name }}</h2>
        <p class="page-desc">节点计划 DAG 依赖图，展示各节点先后关系与进度偏差。</p>
      </div>
      <div class="page-actions">
        <button class="btn primary" @click="openCreate">登记{{ meta.entity }}</button>
      </div>
    </header>

    <!-- 状态卡片 -->
    <div class="stat-row">
      <article class="stat-card" v-for="stat in nodeStats" :key="stat.label">
        <span class="stat-label">{{ stat.label }}</span>
        <strong class="stat-value">{{ stat.value }}</strong>
      </article>
    </div>

    <!-- DAG 图形 -->
    <div class="dag-wrap">
      <svg class="dag-svg" :viewBox="`0 0 ${svgW} ${svgH}`" xmlns="http://www.w3.org/2000/svg">
        <defs>
          <marker id="arrowhead" markerWidth="8" markerHeight="6" refX="8" refY="3" orient="auto">
            <polygon points="0 0, 8 3, 0 6" fill="#94a3b8" />
          </marker>
        </defs>
        <!-- 边 -->
        <line v-for="(edge, idx) in edges" :key="'e' + idx"
              class="dag-edge"
              :x1="edge.x1" :y1="edge.y1" :x2="edge.x2" :y2="edge.y2" />
        <!-- 节点 -->
        <g v-for="(node, idx) in layoutNodes" :key="node.id"
           class="dag-node" :class="{ selected: selectedId === node.id }"
           @click="selectNode(node.id)">
          <rect :x="node.x - 90" :y="node.y - 28" width="180" height="56" rx="6"
                :fill="nodeColor(node)" stroke="#d8dee6" stroke-width="1.5" />
          <text :x="node.x" :y="node.y - 8" text-anchor="middle" font-weight="600">{{ node.节点名称 }}</text>
          <text :x="node.x" :y="node.y + 14" text-anchor="middle" :fill="node.偏差天数 && node.偏差天数 > 0 ? '#ef4444' : '#22c55e'">
            {{ node.偏差天数 != null ? '偏差 ' + (node.偏差天数 > 0 ? '+' : '') + node.偏差天数 + '天' : '待定' }}
          </text>
        </g>
      </svg>
    </div>

    <!-- 节点详情 -->
    <div v-if="selectedNode" class="dag-detail">
      <div>
        <dt>节点名称</dt><dd>{{ selectedNode.节点名称 }}</dd>
        <dt>计划日期</dt><dd>{{ selectedNode.计划日期 }}</dd>
      </div>
      <div>
        <dt>实际日期</dt><dd>{{ selectedNode.实际日期 }}</dd>
        <dt>状态描述</dt><dd>{{ selectedNode.状态描述 }}</dd>
      </div>
    </div>

    <!-- 表格视图切换 -->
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

    <!-- 登记弹窗 -->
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
      <span>{{ rows.length }} 条节点记录</span>
      <span v-if="errorMessage" class="error-text">{{ errorMessage }}</span>
    </footer>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { createEntry, listEntries, moduleMeta, runAction as applyAction } from '@/api/backend-service'
import { loadDeviation } from '@/api/backend-service'
import type { EntryRow } from '@/data/types'

const meta = moduleMeta('milestone')
const rows = ref<EntryRow[]>([])
const errorMessage = ref('')
const showCreate = ref(false)
const creating = ref(false)
const createValues = ref<Record<string, string>>({})
const selectedId = ref<number | null>(null)
const deviationData = ref<any>(null)

const nodeStats = computed(() => [
  { label: '总节点数', value: deviationData.value?.总节点数 ?? rows.value.length },
  { label: '延期节点', value: deviationData.value?.延期节点数 ?? 0 },
  { label: '按期完成', value: deviationData.value?.按期节点数 ?? 0 },
])

const selectedNode = computed(() => {
  if (!selectedId.value || !deviationData.value?.节点详情) return null
  return deviationData.value.节点详情.find((n: any) => n.id === selectedId.value) ?? null
})

function nodeColor(node: any) {
  if (!node.偏差天数 && node.偏差天数 !== 0) return '#f8fafc'
  if (node.偏差天数 > 0) return '#fef0f0'
  return '#f0fdf4'
}

// DAG 布局
const svgW = 640
const svgH = computed(() => Math.max(240, (nodes.value.length) * 90))
const nodes = computed(() => deviationData.value?.节点详情 || [])

const layoutNodes = computed(() => {
  const list = nodes.value
  return list.map((n: any, i: number) => ({
    ...n,
    x: 320,
    y: 60 + i * 85,
  }))
})

const edges = computed(() => {
  const items: { x1: number; y1: number; x2: number; y2: number }[] = []
  const ln = layoutNodes.value
  for (let i = 0; i < ln.length - 1; i++) {
    items.push({
      x1: ln[i].x,
      y1: ln[i].y + 28,
      x2: ln[i + 1].x,
      y2: ln[i + 1].y - 28,
    })
  }
  return items
})

function selectNode(id: number) {
  selectedId.value = selectedId.value === id ? null : id
}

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
    const [payload, dev] = await Promise.all([
      listEntries(meta.key),
      loadDeviation(),
    ])
    rows.value = payload.items
    deviationData.value = dev
  } catch (e: any) {
    errorMessage.value = e.message
  }
}

onMounted(reload)
</script>