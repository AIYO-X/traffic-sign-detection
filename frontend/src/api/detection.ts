import { request } from './client'
import type {
  AnalysisResponse,
  Detection,
  DetectionResponse,
  RealtimeResponse,
  VideoTaskResponse
} from '../types/detection'

export function detectImage(file: File): Promise<DetectionResponse> {
  const form = new FormData()
  form.append('file', file)
  return request<DetectionResponse>('/api/v1/detections/image', { method: 'POST', body: form })
}

/** 实时帧检测：禁用重试，避免帧堆积导致延迟累积。 */
export function detectFrame(blob: Blob, frameId: number): Promise<RealtimeResponse> {
  const form = new FormData()
  form.append('file', blob, 'frame.jpg')
  form.append('frame_id', String(frameId))
  return request<RealtimeResponse>(
    '/api/v1/detections/realtime',
    { method: 'POST', body: form },
    { retries: 0 }
  )
}

export function detectVideo(file: File): Promise<VideoTaskResponse> {
  const form = new FormData()
  form.append('file', file)
  return request<VideoTaskResponse>('/api/v1/detections/video', { method: 'POST', body: form })
}

export function getVideoTask(taskId: string): Promise<VideoTaskResponse> {
  return request<VideoTaskResponse>(`/api/v1/detections/tasks/${encodeURIComponent(taskId)}`, {
    method: 'GET'
  })
}

/** 基于检测结果生成结构化分析报告。 */
export function analyzeDetections(detections: Detection[]): Promise<AnalysisResponse> {
  return request<AnalysisResponse>(
    '/api/v1/detections/analysis',
    {
      method: 'POST',
      body: JSON.stringify({ detections })
    },
    { headers: { 'Content-Type': 'application/json' } }
  )
}
