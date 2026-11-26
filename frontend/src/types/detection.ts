export interface Detection {
  class_id: number
  class_name: string
  confidence: number
  bbox: [number, number, number, number] // x1, y1, x2, y2
  is_warning: boolean
  label: string // 中文名（后端由 categories 填充）
  group: 'sign' | 'road' // 标识 / 道路元素
}

export interface DetectionData {
  detections: Detection[]
  inference_ms: number
  warning_count: number
}

export interface DetectionResponse {
  request_id: string
  data: DetectionData
}

export interface RealtimeData {
  frame_id: number
  detections: Detection[]
  inference_ms: number
  warning_count: number
}

export interface RealtimeResponse {
  request_id: string
  data: RealtimeData
}

export interface VideoTaskData {
  task_id: string
}

export interface VideoTaskResponse {
  request_id: string
  data: {
    task_id: string
    status: 'pending' | 'processing' | 'completed' | 'failed'
    progress: number
    total_frames: number
    warning_count: number
    detections: Detection[]
    error: string | null
  }
}

export interface CategoryStat {
  name: string
  label: string
  count: number
  is_warning: boolean
  avg_confidence: number
  max_confidence: number
}

export interface WarningDetail {
  class_name: string
  label: string
  count: number
  description: string
}

export interface Suggestion {
  class_name: string
  label: string
  advice: string
}

export interface AnalysisData {
  total: number
  warning_count: number
  normal_count: number
  avg_confidence: number
  warning_rate: number
  severity: 'normal' | 'warning' | 'critical'
  summary: string
  categories: CategoryStat[]
  warning_details: WarningDetail[]
  suggestions: Suggestion[]
}

export interface AnalysisResponse {
  request_id: string
  data: AnalysisData
}

export interface ApiError {
  request_id: string
  error: {
    code: string
    message: string
    details: unknown
  }
}
