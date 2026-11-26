<script setup lang="ts">
import { ref, computed, onBeforeUnmount } from 'vue'
import { detectFrame, detectImage, analyzeDetections } from '../api/detection'
import { mapErrorToMessage } from '../api/client'
import type { Detection, DetectionResponse, RealtimeResponse, AnalysisData } from '../types/detection'
import { pushHistory } from '../store/history'
import ClassStats from './ClassStats.vue'
import AnalysisReport from './AnalysisReport.vue'

type Mode = 'live' | 'offline'
type SourceType = 'image' | 'video'

const videoRef = ref<HTMLVideoElement | null>(null)
const canvasRef = ref<HTMLCanvasElement | null>(null)
const imageRef = ref<HTMLImageElement | null>(null)

// ---- 模式与来源 ----
const mode = ref<Mode>('live')            // 默认在线，保持原有行为
const sourceType = ref<SourceType>('image')
const running = ref(false)
const resolution = ref('640x360')

// ---- 检测状态（两种模式共享）----
const errorMessage = ref('')
const hintMessage = ref('')
const fps = ref(0)
const inferenceMs = ref(0)
const detections = ref<Detection[]>([])
const frameCount = ref(0)
const warningFlash = ref(false)
const analysis = ref<AnalysisData | null>(null)

// ---- 离线输入 ----
const offlineFile = ref<File | null>(null)
const offlineUrl = ref('')

const warningCount = computed(() => detections.value.filter(d => d.is_warning).length)
const isLive = computed(() => mode.value === 'live')

// ---- 内部运行态 ----
let stream: MediaStream | null = null
let timer: number | undefined
let stopped = true
let frameId = 0
let inFlight = false

function mapCameraError(err: unknown): string {
  const name = (err as DOMException)?.name
  if (name === 'NotAllowedError' || name === 'PermissionDeniedError') {
    return '摄像头权限被拒绝，请在浏览器地址栏允许摄像头访问，或切换到离线模式'
  }
  if (name === 'NotFoundError' || name === 'DevicesNotFoundError') {
    return '未检测到摄像头设备，请连接摄像头，或切换到离线模式使用本地文件'
  }
  if (name === 'NotReadableError' || name === 'TrackStartError') {
    return '摄像头被其他程序占用，请关闭其他应用，或切换到离线模式'
  }
  if (name === 'OverconstrainedError') {
    return '当前摄像头不支持所选分辨率，请切换为较低分辨率或改用离线模式'
  }
  return mapErrorToMessage(err)
}

/** 统一清理所有运行状态，保证模式切换前后状态一致。 */
function resetState() {
  stopped = true
  running.value = false
  if (timer !== undefined) {
    window.clearTimeout(timer)
    timer = undefined
  }
  inFlight = false
  frameId = 0
  detections.value = []
  fps.value = 0
  inferenceMs.value = 0
  frameCount.value = 0
  warningFlash.value = false
  analysis.value = null
  errorMessage.value = ''
  hintMessage.value = ''
  cleanupStream()
  if (offlineUrl.value) {
    URL.revokeObjectURL(offlineUrl.value)
    offlineUrl.value = ''
  }
  offlineFile.value = null
  // 清空画布
  const canvas = canvasRef.value
  if (canvas) canvas.getContext('2d')?.clearRect(0, 0, canvas.width, canvas.height)
}

function cleanupStream() {
  if (stream) {
    stream.getTracks().forEach(track => track.stop())
    stream = null
  }
  if (videoRef.value) videoRef.value.srcObject = null
}

/** 模式切换：先彻底清理，再切换到目标模式。 */
function switchMode(next: Mode) {
  if (mode.value === next) return
  resetState()
  mode.value = next
  hintMessage.value = next === 'offline'
    ? '离线模式：选择本地图片或视频进行检测，无需摄像头'
    : '在线模式：开启摄像头进行实时检测'
}

function changeSource(next: SourceType) {
  if (sourceType.value === next) return
  resetState()
  sourceType.value = next
  hintMessage.value = next === 'image'
    ? '离线图片：选择一张本地图片进行单帧检测'
    : '离线视频：选择本地视频逐帧检测'
}

// ---- 在线模式：摄像头 ----
async function start() {
  resetState()
  if (!navigator.mediaDevices?.getUserMedia) {
    errorMessage.value = '当前环境不支持摄像头访问（需在 localhost 或 HTTPS 下运行），请使用离线模式'
    return
  }
  const [w, h] = resolution.value.split('x').map(Number)
  try {
    stream = await navigator.mediaDevices.getUserMedia({
      video: { width: { ideal: w }, height: { ideal: h }, facingMode: 'user' },
      audio: false
    })
    const video = videoRef.value
    if (!video) return
    video.srcObject = stream
    await video.play()
    running.value = true
    stopped = false
    scheduleNext(0)
  } catch (err) {
    errorMessage.value = mapCameraError(err)
    cleanupStream()
  }
}

function stop() {
  resetState()
}

// ---- 离线输入处理 ----
function onOfflineFileChange(event: Event) {
  const input = event.target as HTMLInputElement
  const selected = input.files?.[0]
  resetState()
  if (!selected) return
  const allowed = sourceType.value === 'image'
    ? ['image/jpeg', 'image/png', 'image/bmp', 'image/webp']
    : ['video/mp4', 'video/avi', 'video/quicktime', 'video/webm']
  if (!allowed.includes(selected.type)) {
    errorMessage.value = sourceType.value === 'image'
      ? '仅支持 jpg / png / bmp / webp 图片'
      : '仅支持 mp4 / avi / mov / webm 视频'
    return
  }
  const maxBytes = sourceType.value === 'image' ? 20 : 100
  if (selected.size > maxBytes * 1024 * 1024) {
    errorMessage.value = `${sourceType.value === 'image' ? '图片' : '视频'}不能超过 ${maxBytes}MB`
    return
  }
  offlineFile.value = selected
  offlineUrl.value = URL.createObjectURL(selected)

  if (sourceType.value === 'image') {
    // 图片：等待 <img> load 后绘制，并触发单次检测
    requestAnimationFrame(async () => {
      await new Promise(r => setTimeout(r, 60))
      if (mode.value !== 'offline' || !offlineFile.value) return
      await runOfflineImage()
    })
  } else {
    // 视频：等待 <video> 就绪后开始逐帧检测
    requestAnimationFrame(async () => {
      const video = videoRef.value
      if (!video) return
      try {
        await video.play()
        running.value = true
        stopped = false
        scheduleNext(0)
      } catch (err) {
        errorMessage.value = `本地视频播放失败：${mapErrorToMessage(err)}`
      }
    })
  }
}

/** 离线图片：单次检测，复用 /image 接口。 */
async function runOfflineImage() {
  if (!offlineFile.value) return
  errorMessage.value = ''
  running.value = true
  inFlight = true
  const started = performance.now()
  try {
    const response: DetectionResponse = await detectImage(offlineFile.value)
    if (mode.value !== 'offline') return
    applyResult(response.data.detections, response.data.inference_ms, started, true)
  } catch (err) {
    if (mode.value !== 'offline') return
    errorMessage.value = mapErrorToMessage(err)
  } finally {
    inFlight = false
    running.value = false
  }
}

function scheduleNext(delay: number) {
  if (stopped) return
  timer = window.setTimeout(tick, delay)
}

/** 统一帧循环：在线摄像头与离线视频共用同一检测流程。 */
async function tick() {
  if (stopped || inFlight) return
  const video = videoRef.value
  if (!video || video.readyState < 2 || !video.videoWidth) {
    scheduleNext(200)
    return
  }
  if (mode.value === 'offline' && video.ended) {
    stop()
    hintMessage.value = '本地视频播放结束，检测已停止'
    return
  }

  // 抓帧：按画面原始分辨率采集，保证 bbox 坐标与显示一致
  const capture = document.createElement('canvas')
  capture.width = video.videoWidth
  capture.height = video.videoHeight
  const ctx = capture.getContext('2d')
  if (!ctx) return
  ctx.drawImage(video, 0, 0)

  const blob = await new Promise<Blob | null>(resolve =>
    capture.toBlob(resolve, 'image/jpeg', 0.72)
  )
  if (!blob || stopped) {
    scheduleNext(120)
    return
  }

  inFlight = true
  const id = ++frameId
  const started = performance.now()
  try {
    const response: RealtimeResponse = await detectFrame(blob, id)
    if (stopped || id !== frameId) return
    applyResult(response.data.detections, response.data.inference_ms, started, false)
  } catch (err) {
    if (stopped) return
    errorMessage.value = mapErrorToMessage(err)
    stop()
    return
  } finally {
    inFlight = false
  }

  const wait = Math.max(0, 120 - (performance.now() - started))
  scheduleNext(wait)
}

/** 统一结果处理：检测框、统计、告警提示（两种模式共用）。 */
function applyResult(items: Detection[], costMs: number, startedAt: number, single: boolean) {
  detections.value = items
  inferenceMs.value = costMs
  frameCount.value += 1
  fps.value = single ? 0 : Math.round(1000 / Math.max(performance.now() - startedAt, 1))
  if (warningCount.value > 0) {
    warningFlash.value = true
    window.setTimeout(() => (warningFlash.value = false), 600)
  }
  // 单帧（离线图片）：生成完整分析报告；实时：按固定间隔节流刷新
  if (single) {
    pushHistory('camera', 'image', items)
    refreshAnalysis()
  } else {
    const shouldRefresh = frameCount.value % 15 === 0
    if (shouldRefresh && items.length) {
      pushHistory('camera', 'realtime', items)
      refreshAnalysis()
    }
  }
  requestAnimationFrame(drawBoxes)
}

/** 基于当前检测结果生成分析报告（失败静默降级）。 */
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

/** 统一绘制：在线视频/离线视频画在 canvas 上，离线图片画在独立 canvas 上。 */
function drawBoxes() {
  const isImage = mode.value === 'offline' && sourceType.value === 'image'
  const source = isImage ? imageRef.value : videoRef.value
  const canvas = canvasRef.value
  if (!source || !canvas) return
  const ctx = canvas.getContext('2d')
  if (!ctx) return
  const w = isImage ? (imageRef.value?.naturalWidth || 0) : (videoRef.value?.videoWidth || 0)
  const h = isImage ? (imageRef.value?.naturalHeight || 0) : (videoRef.value?.videoHeight || 0)
  if (!w || !h) return
  if (canvas.width !== w || canvas.height !== h) {
    canvas.width = w
    canvas.height = h
  }
  ctx.clearRect(0, 0, w, h)
  const scale = Math.max(1, w / 640)
  const lineWidth = 2 * scale
  const fontSize = Math.round(12 * scale)
  ctx.font = `600 ${fontSize}px -apple-system, "PingFang SC", "Microsoft YaHei", sans-serif`
  ctx.textBaseline = 'middle'

  for (const d of detections.value) {
    const [x1, y1, x2, y2] = d.bbox
    const color = d.is_warning ? '#e11d48' : '#0f9b8e'
    ctx.strokeStyle = color
    ctx.lineWidth = lineWidth
    ctx.lineJoin = 'round'
    const len = Math.min(16 * scale, (x2 - x1) / 3, (y2 - y1) / 3)
    ctx.beginPath()
    ctx.moveTo(x1, y1 + len); ctx.lineTo(x1, y1); ctx.lineTo(x1 + len, y1)
    ctx.moveTo(x2 - len, y1); ctx.lineTo(x2, y1); ctx.lineTo(x2, y1 + len)
    ctx.moveTo(x2, y2 - len); ctx.lineTo(x2, y2); ctx.lineTo(x2 - len, y2)
    ctx.moveTo(x1 + len, y2); ctx.lineTo(x1, y2); ctx.lineTo(x1, y2 - len)
    ctx.stroke()

    const name = d.label || d.class_name
    const label = d.is_warning ? `⚠ ${name}` : name
    const text = `${label}  ${(d.confidence * 100).toFixed(0)}%`
    const padX = 7 * scale
    const labelH = fontSize + 10 * scale
    const labelW = ctx.measureText(text).width + padX * 2
    const labelY = y1 > labelH ? y1 - labelH - 4 * scale : y1 + 4 * scale
    ctx.fillStyle = color
    ctx.beginPath()
    ctx.roundRect(x1, labelY, labelW, labelH, 4 * scale)
    ctx.fill()
    ctx.fillStyle = '#fff'
    ctx.fillText(text, x1 + padX, labelY + labelH / 2)
  }
}

function changeResolution() {
  if (isLive.value && running.value) {
    stop()
    start()
  }
}

onBeforeUnmount(resetState)
</script>

<template>
  <section class="panel" aria-labelledby="camera-panel-title">
    <div class="panel-head">
      <div class="head-copy">
        <h2 id="camera-panel-title">实时检测</h2>
        <p>摄像头实时识别，支持离线文件检测</p>
      </div>

      <!-- 模式切换：置于标题行右侧，状态由分段控件本身表达 -->
      <div class="seg" :class="{ 'seg-ok': !isLive }" role="tablist" aria-label="检测模式">
        <button role="tab" :aria-selected="isLive" :class="{ active: isLive }"
                @click="switchMode('live')">在线摄像头</button>
        <button role="tab" :aria-selected="!isLive" :class="{ active: !isLive }"
                @click="switchMode('offline')">离线文件</button>
      </div>
    </div>

    <p v-if="hintMessage" class="hint-line">{{ hintMessage }}</p>

    <!-- 在线模式工具栏 -->
    <div v-if="isLive" class="camera-toolbar">
      <label class="res-field">
        <span>分辨率</span>
        <select v-model="resolution" :disabled="running" @change="changeResolution">
          <option value="640x360">流畅 640×360</option>
          <option value="960x540">均衡 960×540</option>
          <option value="1280x720">高清 1280×720</option>
        </select>
      </label>
      <button v-if="!running" class="btn-primary" @click="start">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"
             stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path d="m8 5 11 7-11 7V5Z" />
        </svg>
        开启摄像头
      </button>
      <button v-else class="btn-stop" @click="stop">
        <span class="stop-square" aria-hidden="true"></span>
        停止检测
      </button>
    </div>

    <!-- 离线模式工具栏 -->
    <div v-else class="camera-toolbar">
      <div class="seg seg-ok" role="tablist" aria-label="离线输入源">
        <button role="tab" :aria-selected="sourceType === 'image'" :class="{ active: sourceType === 'image' }"
                @click="changeSource('image')">本地图片</button>
        <button role="tab" :aria-selected="sourceType === 'video'" :class="{ active: sourceType === 'video' }"
                @click="changeSource('video')">本地视频</button>
      </div>
      <label class="btn-quiet">
        <input type="file" class="sr-only"
               :accept="sourceType === 'image' ? 'image/jpeg,image/png,image/bmp,image/webp' : 'video/mp4,video/avi,video/quicktime,video/webm'"
               @change="onOfflineFileChange" />
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"
             stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path d="M12 16V4m0 0L8 8m4-4 4 4" /><path d="M4 15v3a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2" />
        </svg>
        {{ offlineFile ? '重新选择' : (sourceType === 'image' ? '选择图片' : '选择视频') }}
      </label>
      <button v-if="running" class="btn-stop" @click="stop">
        <span class="stop-square" aria-hidden="true"></span>
        停止检测
      </button>
      <span v-if="offlineFile" class="file-name" :title="offlineFile.name">{{ offlineFile.name }}</span>
    </div>

    <div class="alert" v-if="errorMessage" role="alert">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"
           stroke-linecap="round" aria-hidden="true">
        <circle cx="12" cy="12" r="9" /><path d="M12 8v5m0 3h.01" />
      </svg>
      <span class="alert-text">
        {{ errorMessage }}
        <button v-if="isLive" class="inline-link" @click="switchMode('offline')">切换到离线模式</button>
      </span>
    </div>

    <!-- 画面区：在线/离线视频共用 video，离线图片用 img -->
    <div class="camera-stage" :class="{ active: running }">
      <template v-if="!isLive && sourceType === 'image'">
        <img v-if="offlineUrl" ref="imageRef" :src="offlineUrl" alt="离线图片" @load="drawBoxes" />
        <canvas ref="canvasRef" class="overlay"></canvas>
      </template>
      <template v-else>
        <video ref="videoRef" playsinline muted autoplay :loop="!isLive"
               aria-label="检测画面"></video>
        <canvas ref="canvasRef" class="overlay"></canvas>
      </template>

      <div v-if="!running && !offlineUrl" class="stage-placeholder">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.4"
             stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path d="M3 7.5A2.5 2.5 0 0 1 5.5 5h8A2.5 2.5 0 0 1 16 7.5v9A2.5 2.5 0 0 1 13.5 19h-8A2.5 2.5 0 0 1 3 16.5v-9Z" />
          <path d="m16 10 5-3v10l-5-3" />
        </svg>
        <p v-if="isLive">点击「开启摄像头」开始实时检测</p>
        <p v-else>选择本地{{ sourceType === 'image' ? '图片' : '视频' }}开始离线检测</p>
      </div>

      <div v-if="running && warningCount" class="warning-flag" :class="{ flash: warningFlash }">
        ⚠ 检测到 {{ warningCount }} 个异常标识
      </div>
    </div>

    <!-- 遥测：两种模式共享 -->
    <div v-if="running || detections.length" class="telemetry">
      <div class="telemetry-item">
        <span class="t-label">{{ isLive || (sourceType === 'video') ? '帧率' : '模式' }}</span>
        <strong v-if="isLive || sourceType === 'video'">{{ fps }} <small>fps</small></strong>
        <strong v-else class="sm">单帧</strong>
      </div>
      <div class="telemetry-item">
        <span class="t-label">推理耗时</span>
        <strong>{{ inferenceMs.toFixed(0) }} <small>ms</small></strong>
      </div>
      <div class="telemetry-item">
        <span class="t-label">目标</span>
        <strong>{{ detections.length }}</strong>
      </div>
      <div class="telemetry-item" :class="{ 'is-warn': warningCount }">
        <span class="t-label">告警</span>
        <strong>{{ warningCount }}</strong>
      </div>
      <div class="telemetry-item">
        <span class="t-label">{{ isLive || sourceType === 'video' ? '累计帧' : '来源' }}</span>
        <strong v-if="isLive || sourceType === 'video'">{{ frameCount }}</strong>
        <strong v-else class="sm">本地</strong>
      </div>
    </div>

    <div v-if="detections.length" class="results">
      <ClassStats :detections="detections" />
      <AnalysisReport v-if="analysis" :analysis="analysis" />
    </div>
  </section>
</template>

<style scoped>
/* 仅保留实时面板特有的画面区、遥测与工具栏样式；
   面板 / 按钮 / 分段控件 / 提示 / 结果等通用规则统一由 theme.css 提供。 */
.camera-toolbar {
  display: flex;
  align-items: flex-end;
  gap: var(--sp-3);
  flex-wrap: wrap;
}

.res-field {
  display: flex;
  flex-direction: column;
  gap: 5px;
}
.res-field span {
  font-size: 11px;
  font-weight: 600;
  color: var(--c-ink-3);
  letter-spacing: 0.02em;
}
.res-field select {
  min-height: 42px;
  padding: 0 var(--sp-3);
  font-size: 12.5px;
  color: var(--c-ink);
  background: var(--c-surface);
  border: 1px solid var(--c-line-strong);
  border-radius: var(--r-control);
  cursor: pointer;
  transition: border-color var(--dur-fast) var(--ease-out);
}
.res-field select:hover:not(:disabled) { border-color: var(--c-primary); }
.res-field select:disabled { opacity: 0.55; cursor: not-allowed; }

.file-name {
  align-self: center;
  max-width: 180px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 11.5px;
  color: var(--c-ink-3);
}

/* ---- 画面 ---- */
.camera-stage {
  position: relative;
  width: 100%;
  aspect-ratio: 16 / 9;
  margin-top: var(--sp-5);
  overflow: hidden;
  border-radius: 12px;
  background: #101b30;
  border: 1px solid var(--c-line);
  box-shadow: var(--shadow-control);
  animation: rise-in var(--dur-base) var(--ease-out) both;
}
.camera-stage.active { border-color: var(--c-primary-tint); }
.camera-stage video,
.camera-stage img,
.camera-stage .overlay {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  object-fit: contain;
}
.camera-stage .overlay { pointer-events: none; }
.stage-placeholder {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: var(--sp-3);
  color: #6b7d9e;
}
.stage-placeholder svg { width: 44px; height: 44px; opacity: 0.75; }
.stage-placeholder p { margin: 0; font-size: 12.5px; }
.warning-flag {
  position: absolute;
  left: 12px;
  bottom: 12px;
  padding: 6px 12px;
  font-size: 12px;
  font-weight: 650;
  color: #fff;
  background: var(--c-warn);
  border-radius: var(--r-chip);
  box-shadow: 0 4px 14px rgba(225, 29, 72, 0.35);
  transition: transform var(--dur-fast) var(--ease-spring);
}
.warning-flag.flash { transform: scale(1.08); }

/* ---- 遥测 ---- */
.telemetry {
  display: grid;
  grid-template-columns: repeat(5, 1fr);
  gap: 6px;
  margin-top: var(--sp-4);
}
.telemetry-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 3px;
  padding: var(--sp-3) 4px;
  background: var(--c-surface-soft);
  border: 1px solid var(--c-line);
  border-radius: var(--r-sm);
}
.t-label { font-size: 10.5px; color: var(--c-ink-3); }
.telemetry-item strong {
  font-size: 17px;
  font-weight: 650;
  color: var(--c-ink);
  font-variant-numeric: tabular-nums;
}
.telemetry-item strong.sm { font-size: 13px; }
.telemetry-item strong small { font-size: 10px; font-weight: 500; color: var(--c-ink-3); }
.telemetry-item.is-warn strong { color: var(--c-warn); }

@media (max-width: 460px) {
  .telemetry { grid-template-columns: repeat(3, 1fr); }
}
</style>
