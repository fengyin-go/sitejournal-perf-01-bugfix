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

// ── 整改申请 / 受理回执流程 ──────────────────────────────

export interface RectifyApplication {
  申请编号: string
  验收编号: string
  验收ID?: number
  工序名称: string
  整改事项: string
  责任班组: string
  整改期限: string
  负责人?: string
  申请状态: '受理中' | '已受理' | '已拒绝' | string
  受理结论: '已受理' | '已拒绝' | null
  回执编号: string | null
  回执消息: string | null
  rectify_id: number | null
  整改登记编号: string | null
  created_at: string
  updated_at: string
  history?: { at: string; event: string; state: string; detail?: string }[]
  [key: string]: unknown
}

export interface ApplicationListResult {
  ok: boolean
  items: RectifyApplication[]
  total: number
}

export interface ApplicationActionResult {
  ok: boolean
  message: string
  application?: RectifyApplication
  entry?: RectifyApplication
  detail?: string
}

async function parseJsonOrThrow<T>(response: Response, fallback: string): Promise<T> {
  const text = await response.text()
  let data: any = null
  try {
    data = text ? JSON.parse(text) : null
  } catch {
    data = null
  }
  if (!response.ok) {
    const detail = data?.detail ?? data?.message ?? `接口返回 ${response.status}`
    throw new Error(typeof detail === 'string' ? detail : fallback)
  }
  return data as T
}

export async function listRectifyApplications(
  验收编号?: string,
): Promise<ApplicationListResult> {
  const query = new URLSearchParams()
  if (验收编号) query.set('验收编号', 验收编号)
  const suffix = query.toString() ? `?${query.toString()}` : ''
  const response = await request(`/api/rectify-applications${suffix}`)
  return parseJsonOrThrow<ApplicationListResult>(response, '整改申请读取失败')
}

export async function createRectifyApplication(
  values: Record<string, string | number>,
): Promise<ApplicationActionResult> {
  const response = await request('/api/rectify-applications', {
    method: 'POST',
    body: JSON.stringify(values),
  })
  return parseJsonOrThrow<ApplicationActionResult>(response, '整改申请发起失败')
}

export async function deliverApplicationReceipt(
  appNo: string,
  conclusion: '已受理' | '已拒绝',
  message?: string,
): Promise<ApplicationActionResult> {
  const response = await request(
    `/api/rectify-applications/${encodeURIComponent(appNo)}/receipt`,
    {
      method: 'POST',
      body: JSON.stringify({ 结论: conclusion, 消息: message ?? '' }),
    },
  )
  return parseJsonOrThrow<ApplicationActionResult>(response, '受理回执送达失败')
}

export async function continueApplication(
  appNo: string,
): Promise<ApplicationActionResult> {
  const response = await request(
    `/api/rectify-applications/${encodeURIComponent(appNo)}/continue`,
    { method: 'POST' },
  )
  return parseJsonOrThrow<ApplicationActionResult>(response, '凭原申请办理失败')
}
