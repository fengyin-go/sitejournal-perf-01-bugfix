import { request } from './client'
import { moduleMeta } from '@/data/modules'
import type { ActionResult, EntryRow, OverviewResult, PageResult } from '@/data/types'

export { moduleMeta }

export async function listEntries(
  key: string,
  filters: Record<string, string> = {},
): Promise<PageResult> {
  const query = new URLSearchParams(filters)
  query.set('size', '200')
  const items: EntryRow[] = []
  for (let page = 1; ; page++) {
    query.set('page', String(page))
    const response = await request(`/api/${key}?${query}`)
    if (!response.ok) throw new Error('业务数据读取失败')
    const result: PageResult = await response.json()
    items.push(...result.items)
    if (!result.items.length || items.length >= result.total) {
      return { ...result, items, total: items.length }
    }
  }
}

export async function createEntry(
  key: string,
  values: Record<string, string>,
): Promise<ActionResult> {
  const response = await request(`/api/${key}`, {
    method: 'POST',
    body: JSON.stringify({ values }),
  })
  return await response.json()
}

export async function runAction(
  key: string,
  id: number,
  action: string,
): Promise<ActionResult> {
  const response = await request(`/api/${key}/${id}/actions`, {
    method: 'POST',
    body: JSON.stringify({ action }),
  })
  return await response.json()
}

export async function downloadEntries(
  key: string,
  filters: Record<string, string> = {},
): Promise<void> {
  const query = new URLSearchParams(filters).toString()
  const response = await request(`/api/${key}/export?${query}`)
  if (!response.ok) throw new Error('业务数据导出失败')
  const url = URL.createObjectURL(await response.blob())
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = `${key}.csv`
  document.body.appendChild(anchor)
  anchor.click()
  document.body.removeChild(anchor)
  URL.revokeObjectURL(url)
}

export async function loadOverview(): Promise<OverviewResult> {
  const response = await request('/api/overview')
  if (!response.ok) throw new Error('运营概览读取失败')
  return await response.json()
}

export async function loadProgressChain(): Promise<any> {
  const response = await request('/api/progress/chain')
  if (!response.ok) throw new Error('施工链读取失败')
  return await response.json()
}

export async function loadDeviation(): Promise<any> {
  const response = await request('/api/progress/deviation')
  if (!response.ok) throw new Error('进度偏差读取失败')
  return await response.json()
}

export async function loadSafetyQuality(): Promise<any> {
  const response = await request('/api/progress/safety-quality')
  if (!response.ok) throw new Error('质量安全状态读取失败')
  return await response.json()
}

export async function loadInventory(): Promise<any> {
  const response = await request('/api/progress/inventory')
  if (!response.ok) throw new Error('材料库存读取失败')
  return await response.json()
}

export async function loadCrossModule(): Promise<any> {
  const response = await request('/api/progress/cross-module')
  if (!response.ok) throw new Error('跨模块联动读取失败')
  return await response.json()
}

export async function loadCompletionCheck(): Promise<any> {
  const response = await request('/api/progress/completion-check')
  if (!response.ok) throw new Error('竣工条件检查读取失败')
  return await response.json()
}
