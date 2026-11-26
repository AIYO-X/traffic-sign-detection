<script setup lang="ts">
import { ref, computed, onBeforeUnmount } from 'vue'
import { detectImage, detectVideo, getVideoTask, analyzeDetections } from '../api/detection'
import { mapErrorToMessage } from '../api/client'
import type { Detection, AnalysisData } from '../types/detection'
import { pushHistory } from '../store/history'
import ClassStats from './ClassStats.vue'
import AnalysisReport from './AnalysisReport.vue'

type SourceType = 'image' | 'video'

const sourceType = ref<SourceType>('image')
const file = ref<File | null>(null)
const imageUrl = ref('')
const detections = ref<Detection[]>([])
const loading = ref(false)
const errorMessage = ref('')
const inferenceMs = ref(0)
const analysis = ref<AnalysisData | null>(null)

const canvasRef = ref<HTMLCanvasElement | null>(null)
const imageRef = ref<HTMLImageElement | null>(null)
const inputRef = ref<HTMLInputElement | null>(null)
const dragOver = ref(false)

// 视频异步任务状态
const taskId = ref('')
const status = ref('')
const progress = ref(0)
const totalFrames = ref(0)
let timer: number | undefined

const percent = computed(() =>
  totalFrames.value ? Math.round((progress.value / totalFrames.value) * 100) : 0
)
const warningCount = computed(() => detections.value.filter(d => d.is_warning).length)
const isImage = computed(() => sourceType.value === 'image')
const accept = computed(() =>
  isImage.value
    ? 'image/jpeg,image/png,image/bmp,image/webp'
    : 'video/mp4,video/avi,video/quicktime,video/webm'
)

/** 统一状态复位：切换输入源、重选文件、卸载时调用，保证两种来源状态一致。 */
function resetState(): void {
  stopPolling()
  file.value = null
  detections.value = []
  errorMessage.value = ''
  loading.value = false
  taskId.value = ''
  status.value = ''
  progress.value = 0
  totalFrames.value = 0
  inferenceMs.value = 0
  analysis.value = null
  if (imageUrl.value) {
    URL.revokeObjectURL(imageUrl.value)
    imageUrl.value = ''
  }
}

/** 基于当前检测结果生成分析报告（失败时静默降级，不影响主流程）。 */
async function refreshAnalysis(): Promise<void> {
  if (!detections.value.length) {
    analysis.value = null
    return
  }
  try {
    const response = await analyzeDetections(detections.value)
    analysis.value = response.data
  } catch {
    analysis.value = null
  }
}

function changeSource(type: SourceType): void {
  if (sourceType.value === type) return
  sourceType.value = type
  resetState()
  const input = inputRef.value
  if (input) input.value = ''
}

function onFileChange(event: Event): void {
  const input = event.target as HTMLInputElement
  const selected = input.files?.[0]
  resetState()
  if (!selected) return

  const accepted = isImage.value
    ? ['image/jpeg', 'image/png', 'image/bmp', 'image/webp']
    : ['video/mp4', 'video/avi', 'video/quicktime', 'video/webm']
  if (!accepted.includes(selected.type)) {
    errorMessage.value = isImage.value
      ? '仅支持 jpg / png / bmp / webp 图片'
      : '仅支持 mp4 / avi / mov / webm 视频'
    return
  }
  const limitMb = isImage.value ? 20 : 100
  if (selected.size > limitMb * 1024 * 1024) {
    errorMessage.value = isImage.value ? '图片不能超过 20MB' : '视频不能超过 100MB'
    return
  }

  file.value = selected
  if (isImage.value) imageUrl.value = URL.createObjectURL(selected)
}

function onDrop(event: DragEvent): void {
  dragOver.value = false
  const dropped = event.dataTransfer?.files?.[0]
  if (!dropped) return
  const input = inputRef.value
  if (!input) return
  const transfer = new DataTransfer()
  transfer.items.add(dropped)
  input.files = transfer.files
  onFileChange({ target: input } as unknown as Event)
}

function drawBoxes(): void {
  const canvas = canvasRef.value
  const img = imageRef.value
  if (!canvas || !img || !img.complete) return
  const ctx = canvas.getContext('2d')
  if (!ctx) return
  canvas.width = img.naturalWidth
  canvas.height = img.naturalHeight
  ctx.clearRect(0, 0, canvas.width, canvas.height)
  const scale = Math.max(1, canvas.width / 640)
  const lineWidth = 2 * scale
  const fontSize = Math.round(13 * scale)
  ctx.font = `600 ${fontSize}px -apple-system, "PingFang SC", "Microsoft YaHei", sans-serif`
  ctx.textBaseline = 'middle'

  for (const d of detections.value) {
    const [x1, y1, x2, y2] = d.bbox
    const color = d.is_warning ? '#e11d48' : '#0f9b8e'
    ctx.strokeStyle = color
    ctx.lineWidth = lineWidth
    ctx.lineJoin = 'round'

    const len = Math.min(18 * scale, (x2 - x1) / 3, (y2 - y1) / 3)
    const x = x1, y = y1, w = x2 - x1, h = y2 - y1
    ctx.beginPath()
    ctx.moveTo(x, y + len); ctx.lineTo(x, y); ctx.lineTo(x + len, y)
    ctx.moveTo(x + w - len, y); ctx.lineTo(x + w, y); ctx.lineTo(x + w, y + len)
    ctx.moveTo(x + w, y + h - len); ctx.lineTo(x + w, y + h); ctx.lineTo(x + w - len, y + h)
    ctx.moveTo(x + len, y + h); ctx.lineTo(x, y + h); ctx.lineTo(x, y + h - len)
    ctx.stroke()

    const name = d.label || d.class_name
    const label = d.is_warning ? `⚠ ${name}` : name
    const text = `${label}  ${(d.confidence * 100).toFixed(1)}%`
    const padX = 8 * scale
    const labelH = fontSize + 12 * scale
    const labelW = ctx.measureText(text).width + padX * 2
    const labelY = y > labelH ? y - labelH - 4 * scale : y + 4 * scale
    ctx.fillStyle = color
    ctx.beginPath()
    ctx.roundRect(x, labelY, labelW, labelH, 5 * scale)
    ctx.fill()
    ctx.fillStyle = '#ffffff'
    ctx.fillText(text, x + padX, labelY + labelH / 2)
  }
}

async function runDetect(): Promise<void> {
  if (!file.value) {
    errorMessage.value = isImage.value ? '请先选择图片' : '请先选择视频'
    return
  }
  loading.value = true
  errorMessage.value = ''

  if (isImage.value) {
    try {
      const response = await detectImage(file.value)
      detections.value = response.data.detections
      inferenceMs.value = response.data.inference_ms
      pushHistory('file', 'image', response.data.detections)
      await refreshAnalysis()
      requestAnimationFrame(drawBoxes)
    } catch (err) {
      errorMessage.value = mapErrorToMessage(err)
    } finally {
      loading.value = false
    }
    return
  }

  try {
    const response = await detectVideo(file.value)
    taskId.value = response.data.task_id
    status.value = 'pending'
    startPolling()
  } catch (err) {
    errorMessage.value = mapErrorToMessage(err)
    loading.value = false
  }
}

function startPolling(): void {
  stopPolling()
  timer = window.setInterval(async () => {
    if (!taskId.value) return
    try {
      const response = await getVideoTask(taskId.value)
      const data = response.data
      status.value = data.status
      progress.value = data.progress
      totalFrames.value = data.total_frames
      detections.value = data.detections
      if (data.status === 'completed' || data.status === 'failed') {
        if (data.status === 'failed') errorMessage.value = data.error ?? '视频检测失败'
        stopPolling()
        loading.value = false
        if (data.status === 'completed') {
          pushHistory('file', 'video', data.detections)
          await refreshAnalysis()
        }
      }
    } catch (err) {
      errorMessage.value = mapErrorToMessage(err)
      stopPolling()
      loading.value = false
    }
  }, 1000)
}

function stopPolling(): void {
  if (timer !== undefined) {
    window.clearInterval(timer)
    timer = undefined
  }
}

onBeforeUnmount(() => {
  stopPolling()
  if (imageUrl.value) URL.revokeObjectURL(imageUrl.value)
})
</script>

<template>
  <section class="panel" aria-labelledby="file-panel-title">
    <div class="panel-head">
      <div class="head-copy">
        <h2 id="file-panel-title">文件检测</h2>
        <p>上传本地图片或视频进行目标识别</p>
      </div>
      <div class="seg" role="tablist" aria-label="文件类型">
        <button role="tab" :aria-selected="isImage" :class="{ active: isImage }"
                @click="changeSource('image')">图片</button>
        <button role="tab" :aria-selected="!isImage" :class="{ active: !isImage }"
                @click="changeSource('video')">视频</button>
      </div>
    </div>

    <div class="upload-zone"
         :class="{ 'is-drag': dragOver, 'has-file': !!file }"
         @dragover.prevent="dragOver = true"
         @dragleave.prevent="dragOver = false"
         @drop.prevent="onDrop">
      <input ref="inputRef" id="file-input" type="file" class="sr-only"
             :accept="accept" @change="onFileChange" />
      <label for="file-input" class="upload-label">
        <span class="upload-icon" aria-hidden="true">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"
               stroke-linecap="round" stroke-linejoin="round">
            <path d="M12 16V4m0 0L8 8m4-4 4 4" />
            <path d="M4 15v3a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-3" />
          </svg>
        </span>
        <span class="upload-text">
          <strong>{{ file ? file.name : (isImage ? '选择图片' : '选择视频') }}</strong>
          <small>{{ file
            ? '点击可重新选择，或拖拽替换'
            : (isImage ? '点击选择或将图片拖拽到此处 · 最大 20MB' : '点击选择或将视频拖拽到此处 · 最大 100MB') }}</small>
        </span>
      </label>
    </div>

    <div class="actions">
      <button class="btn-primary" :disabled="loading || !file" @click="runDetect">
        <span v-if="loading" class="spinner" aria-hidden="true"></span>
        <svg v-else viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"
             stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <circle cx="11" cy="11" r="7" /><path d="m20 20-3.5-3.5" />
        </svg>
        {{ loading ? '检测中…' : '开始检测' }}
      </button>
    </div>

    <div v-if="errorMessage" class="alert" role="alert">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"
           stroke-linecap="round" aria-hidden="true">
        <circle cx="12" cy="12" r="9" /><path d="M12 8v5m0 3h.01" />
      </svg>
      <span>{{ errorMessage }}</span>
    </div>

    <div v-if="isImage && imageUrl" class="preview">
      <img ref="imageRef" :src="imageUrl" alt="待检测图片" @load="drawBoxes" />
      <canvas ref="canvasRef" class="overlay" />
      <span v-if="loading" class="preview-sheen" aria-hidden="true"></span>
    </div>

    <div v-if="!isImage && taskId" class="task">
      <div class="task-top">
        <span class="task-label">处理进度</span>
        <span class="task-status" :class="status">
          <span class="status-dot" aria-hidden="true"></span>
          {{ status === 'processing' ? '检测中' : status === 'completed' ? '已完成' : status === 'failed' ? '失败' : '排队中' }}
        </span>
      </div>
      <div class="progress-bar" role="progressbar" :aria-valuenow="percent" aria-valuemin="0" aria-valuemax="100">
        <div class="progress-fill" :style="{ width: percent + '%' }"></div>
      </div>
      <p class="hint">已处理 {{ progress }} / {{ totalFrames }} 帧 · {{ percent }}%</p>
      <p class="task-id mono">任务 ID {{ taskId }}</p>
    </div>

    <div v-if="detections.length" class="results">
      <div class="result-meta">
        <span class="meta-item"><b>{{ detections.length }}</b> 个目标</span>
        <span class="meta-sep" aria-hidden="true"></span>
        <span class="meta-item" :class="{ 'is-warn': warningCount }"><b>{{ warningCount }}</b> 个告警</span>
        <template v-if="isImage">
          <span class="meta-sep" aria-hidden="true"></span>
          <span class="meta-item mono">{{ inferenceMs.toFixed(0) }} ms</span>
        </template>
      </div>
      <ul class="detect-list">
        <li v-for="(d, index) in detections" :key="index"
            :class="{ warning: d.is_warning }"
            :style="{ animationDelay: `${Math.min(index, 20) * 40}ms` }">
          <span class="list-dot" aria-hidden="true"></span>
          <div class="list-body">
            <strong>{{ d.label || d.class_name }}</strong>
            <span class="list-detail">置信度 {{ (d.confidence * 100).toFixed(1) }}%<template v-if="isImage"> · 框 [{{ d.bbox.map(v => Math.round(v)).join(', ') }}]</template></span>
          </div>
          <span v-if="d.is_warning" class="warn-badge">告警</span>
        </li>
      </ul>
      <ClassStats :detections="detections" />
      <AnalysisReport v-if="analysis" :analysis="analysis" />
    </div>
  </section>
</template>
