/**
 * 检测历史轻量 store：跨组件共享检测记录，供数据可视化大屏消费。
 * 使用 Vue 响应式原语，无外部依赖，保持 exe 离线运行。
 */
import { reactive, readonly } from 'vue'
import type { Detection } from '../types/detection'

export interface HistoryRecord {
  id: number
  time: number
  source: 'camera' | 'file'
  kind: 'image' | 'video' | 'realtime'
  total: number
  warningCount: number
  detections: Detection[]
}

interface HistoryState {
  records: HistoryRecord[]
  totalTargets: number
  totalWarnings: number
  totalRuns: number
  byClass: Record<string, { label: string; count: number; warning: boolean }>
}

const state = reactive<HistoryState>({
  records: [],
  totalTargets: 0,
  totalWarnings: 0,
  totalRuns: 0,
  byClass: {}
})

let seq = 0
const MAX_RECORDS = 200

export function pushHistory(
  source: HistoryRecord['source'],
  kind: HistoryRecord['kind'],
  detections: Detection[]
): void {
  const warningCount = detections.filter((d) => d.is_warning).length
  const record: HistoryRecord = {
    id: ++seq,
    time: Date.now(),
    source,
    kind,
    total: detections.length,
    warningCount,
    detections
  }

  state.records.push(record)
  if (state.records.length > MAX_RECORDS) state.records.shift()

  state.totalRuns += 1
  state.totalTargets += record.total
  state.totalWarnings += warningCount

  for (const d of detections) {
    const entry = state.byClass[d.class_name] ?? {
      label: d.label || d.class_name,
      count: 0,
      warning: d.is_warning
    }
    entry.count += 1
    entry.warning = entry.warning || d.is_warning
    state.byClass[d.class_name] = entry
  }
}

/** 读取历史状态的只读视图，供大屏组件消费。 */
export function useHistory() {
  return readonly(state)
}
