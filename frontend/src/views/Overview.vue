<template>
  <section class="page">
    <header class="page-head">
      <div>
        <h2>运营概览</h2>
        <p class="page-desc">汇总各业务模块的关键指标，突出进度偏差、安全隐患和材料库存。</p>
      </div>
    </header>
    <p v-if="state === 'error'" role="alert">概览暂时无法读取。 <button class="btn" @click="reload">重试</button></p>
    <p v-else-if="state === 'loading'" role="status">正在读取概览…</p>
    <template v-if="state === 'ready'">
      <!-- 核心指标卡片 -->
      <div class="stat-row">
        <article v-for="card in cards" :key="card.label" class="stat-card" :class="{ 'stat-warn': card.highlight }">
          <span class="stat-label">{{ card.label }}</span>
          <strong class="stat-value">{{ card.value }}</strong>
        </article>
      </div>

      <!-- 进度偏差 -->
      <section v-if="deviation" class="overview-section">
        <h3>进度偏差</h3>
        <div class="stat-row">
          <article class="stat-card">
            <span class="stat-label">延期节点</span>
            <strong class="stat-value" style="color: #e74c3c">{{ deviation.延期节点数 }}</strong>
          </article>
          <article class="stat-card">
            <span class="stat-label">按期节点</span>
            <strong class="stat-value" style="color: #27ae60">{{ deviation.按期节点数 }}</strong>
          </article>
        </div>
        <div class="table-scroll"><table class="data-table">
          <thead><tr><th>节点名称</th><th>计划日期</th><th>实际日期</th><th>偏差天数</th><th>状态描述</th></tr></thead>
          <tbody>
            <tr v-for="node in (deviation?.节点详情 || [])" :key="node.id"
                :style="{ backgroundColor: node.偏差天数 && node.偏差天数 > 0 ? '#fef0f0' : '' }">
              <td>{{ node.节点名称 }}</td>
              <td>{{ node.计划日期 }}</td>
              <td>{{ node.实际日期 }}</td>
              <td :style="{ color: node.偏差天数 && node.偏差天数 > 0 ? '#e74c3c' : '#27ae60' }">
                {{ node.偏差天数 != null ? (node.偏差天数 > 0 ? '+' + node.偏差天数 : node.偏差天数) : '—' }}
              </td>
              <td>{{ node.状态描述 }}</td>
            </tr>
          </tbody>
        </table></div>
      </section>

      <!-- 质量安全状态 -->
      <section v-if="safetyData" class="overview-section">
        <h3>质量安全</h3>
        <div class="stat-row">
          <article class="stat-card stat-warn">
            <span class="stat-label">安全隐患</span>
            <strong class="stat-value">{{ safetyData.安全隐患数 }}</strong>
          </article>
          <article class="stat-card stat-warn">
            <span class="stat-label">未关闭整改</span>
            <strong class="stat-value">{{ safetyData.未关闭整改 }}</strong>
          </article>
          <article class="stat-card">
            <span class="stat-label">未通过验收</span>
            <strong class="stat-value">{{ safetyData.未通过验收数 }}</strong>
          </article>
        </div>
        <div v-if="safetyData.安全检查联动?.length" class="table-scroll"><table class="data-table">
          <thead><tr><th>检查部位</th><th>隐患描述</th><th>关联整改</th><th>整改状态</th></tr></thead>
          <tbody>
            <tr v-for="item in safetyData.安全检查联动" :key="item.检查ID"
                :style="{ backgroundColor: item.整改已确认 ? '#f0fef0' : '#fef0f0' }">
              <td>{{ item.检查部位 }}</td>
              <td>{{ item.隐患描述 }}</td>
              <td>{{ item.关联整改 }}</td>
              <td>{{ item.整改已确认 ? '已完成' : '待整改' }}</td>
            </tr>
          </tbody>
        </table></div>
      </section>

      <!-- 材料库存 -->
      <section v-if="inventory?.材料库存?.length" class="overview-section">
        <h3>材料库存</h3>
        <div class="table-scroll"><table class="data-table">
          <thead><tr><th>材料名称</th><th>进场总量</th><th>退场总量</th><th>净库存</th><th>库存状态</th></tr></thead>
          <tbody>
            <tr v-for="m in inventory.材料库存" :key="m.材料名称"
                :style="{ backgroundColor: m.库存状态 === '缺货' ? '#fef0f0' : m.库存状态 === '紧张' ? '#fff8e1' : '#f0fef0' }">
              <td>{{ m.材料名称 }}</td>
              <td>{{ m.进场总量 }}</td>
              <td>{{ m.退场总量 }}</td>
              <td>{{ m.净库存 }}</td>
              <td>{{ m.库存状态 }}</td>
            </tr>
          </tbody>
        </table></div>
      </section>

      <!-- 竣工条件 -->
      <section v-if="completionCheck" class="overview-section">
        <h3>竣工条件检查</h3>
        <div class="stat-row">
          <article class="stat-card" :class="{ 'stat-warn': !completionCheck.可竣工 }">
            <span class="stat-label">可竣工</span>
            <strong class="stat-value" :style="{ color: completionCheck.可竣工 ? '#27ae60' : '#e74c3c' }">
              {{ completionCheck.可竣工 ? '是' : '否' }}
            </strong>
          </article>
        </div>
        <div v-if="completionCheck.缺失条件?.length" class="missing-conditions">
          <strong>缺失条件：</strong>
          <ul>
            <li v-for="(cond, idx) in completionCheck.缺失条件" :key="idx">{{ cond }}</li>
          </ul>
        </div>
      </section>

      <!-- 业务模块表格 -->
      <div class="table-scroll"><table class="data-table">
        <thead>
          <tr><th>业务模块</th><th>记录总数</th><th>待处理</th><th>异常量</th></tr>
        </thead>
        <tbody>
          <tr v-for="row in moduleRows" :key="row.name">
            <td>{{ row.name }}</td>
            <td>{{ row.created }}</td>
            <td>{{ row.pending }}</td>
            <td>{{ row.abnormal }}</td>
          </tr>
        </tbody>
      </table></div>
    </template>
  </section>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'

import { fetchJson } from '@/api/client'
import { loadDeviation, loadSafetyQuality, loadInventory, loadCompletionCheck } from '@/api/backend-service'

type Overview = {
  cards: { label: string; value: number; highlight?: boolean }[]
  modules: { name: string; created: number; pending: number; abnormal: number }[]
}

const cards = ref<Overview['cards']>([])
const moduleRows = ref<Overview['modules']>([])
const deviation = ref<any>(null)
const safetyData = ref<any>(null)
const inventory = ref<any>(null)
const completionCheck = ref<any>(null)

const state = ref<'loading' | 'ready' | 'error'>('loading')
async function reload() {
  state.value = 'loading'
  try {
    const payload = await fetchJson<Overview>('/api/overview')
    cards.value = payload.cards.map((c) => ({
      ...c,
      highlight: ['安全隐患数', '未关闭整改', '延期节点数'].includes(c.label) && c.value > 0,
    }))
    moduleRows.value = payload.modules

    // 并行加载进度相关数据
    const [dev, safety, inv, comp] = await Promise.allSettled([
      loadDeviation(),
      loadSafetyQuality(),
      loadInventory(),
      loadCompletionCheck(),
    ])
    if (dev.status === 'fulfilled') deviation.value = dev.value
    if (safety.status === 'fulfilled') safetyData.value = safety.value
    if (inv.status === 'fulfilled') inventory.value = inv.value
    if (comp.status === 'fulfilled') completionCheck.value = comp.value

    state.value = 'ready'
  } catch {
    state.value = 'error'
  }
}
onMounted(reload)
</script>
