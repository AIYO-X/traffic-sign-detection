<script setup lang="ts">
import CameraDetector from './components/CameraDetector.vue'
import FileDetector from './components/FileDetector.vue'
import Dashboard from './components/Dashboard.vue'
</script>

<template>
  <main class="app">
    <header class="masthead">
      <div class="masthead-badge">
        <span class="badge-dot" aria-hidden="true"></span>
        YOLO11 目标检测
      </div>
      <h1>交通信号标识视觉检测系统</h1>
      <p>基于 YOLO11 · 支持摄像头实时识别与本地文件检测 · AI 智能分析</p>
      <div class="masthead-stats">
        <span>实时检测</span>
        <span class="dot" aria-hidden="true"></span>
        <span>文件检测</span>
        <span class="dot" aria-hidden="true"></span>
        <span>数据大屏</span>
      </div>
    </header>

    <div class="workspace">
      <CameraDetector />
      <FileDetector />
      <Dashboard />
    </div>
  </main>
</template>

<style scoped>
.app {
  width: min(100% - 40px, 1060px);
  margin-inline: auto;
  padding: clamp(24px, 4vw, 44px) 0 var(--sp-10);
}

/* ---- 页头：渐变横幅 + 品牌徽标，营造科技大屏氛围 ---- */
.masthead {
  position: relative;
  margin-bottom: clamp(24px, 4vw, 36px);
  padding: clamp(28px, 4vw, 44px) clamp(24px, 4vw, 40px);
  color: #fff;
  background: var(--c-gradient);
  border-radius: var(--r-card);
  box-shadow: 0 16px 40px rgba(59, 91, 219, 0.28);
  overflow: hidden;
  animation: rise-in var(--dur-slow) var(--ease-out) both;
}

/* 横幅装饰光斑 */
.masthead::before {
  content: '';
  position: absolute;
  inset: 0;
  background:
    radial-gradient(500px 200px at 85% 20%, rgba(255, 255, 255, 0.18), transparent 60%),
    radial-gradient(400px 180px at 10% 110%, rgba(14, 165, 233, 0.35), transparent 55%);
  pointer-events: none;
}

.masthead > * {
  position: relative;
}

.masthead-badge {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 5px 14px;
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.02em;
  color: #fff;
  background: rgba(255, 255, 255, 0.16);
  border: 1px solid rgba(255, 255, 255, 0.28);
  border-radius: var(--r-chip);
  backdrop-filter: blur(4px);
}

.badge-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #7ef0d3;
  box-shadow: 0 0 0 3px rgba(126, 240, 211, 0.3);
  animation: pulse 2s ease-in-out infinite;
}

.masthead h1 {
  margin: var(--sp-4) 0 0;
  font-size: clamp(24px, 4vw, 34px);
  font-weight: 700;
  letter-spacing: -0.02em;
  line-height: 1.25;
  color: #fff;
}

.masthead p {
  margin: var(--sp-2) 0 0;
  font-size: clamp(13px, 1.5vw, 14.5px);
  color: rgba(255, 255, 255, 0.85);
}

.masthead-stats {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: var(--sp-3);
  margin-top: var(--sp-5);
  font-size: 12px;
  color: rgba(255, 255, 255, 0.9);
}
.masthead-stats .dot {
  width: 4px;
  height: 4px;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.5);
}

/* ---- 工作区：单列分层，minmax(0,1fr) 防止内容撑出横向滚动 ---- */
.workspace {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: clamp(18px, 2.4vw, 24px);
  align-items: start;
}

@media (max-width: 520px) {
  .app {
    width: min(100% - 24px, 1060px);
  }
  .masthead-stats { gap: var(--sp-2); }
}
</style>
