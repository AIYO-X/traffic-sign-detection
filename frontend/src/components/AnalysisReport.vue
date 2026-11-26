<script setup lang="ts">
import { computed } from 'vue'
import type { AnalysisData } from '../types/detection'

const props = defineProps<{
  analysis: AnalysisData
}>()

const emit = defineEmits<{ (e: 'copy'): void }>()

const severityText = computed(() => {
  if (props.analysis.severity === 'critical') return '严重告警'
  if (props.analysis.severity === 'warning') return '存在告警'
  return '状态正常'
})

const severityClass = computed(() => `sev-${props.analysis.severity}`)

// 类别分布条形图：按 count 归一化为百分比宽度
const maxCount = computed(() =>
  Math.max(1, ...props.analysis.categories.map((c) => c.count))
)

// 环形图：正常 vs 告警占比
const donut = computed(() => {
  const total = props.analysis.total || 1
  const warnPct = (props.analysis.warning_count / total) * 100
  return `conic-gradient(var(--c-warn) 0 ${warnPct}%, var(--c-ok) ${warnPct}% 100%)`
})

// 报告文本：用于复制导出
const reportText = computed(() => {
  const lines: string[] = []
  lines.push('═══ 交通信号标识检测分析报告 ═══')
  lines.push('')
  lines.push(`【概览】目标 ${props.analysis.total} · 告警 ${props.analysis.warning_count} · 平均置信度 ${(props.analysis.avg_confidence * 100).toFixed(1)}%`)
  lines.push(`【结论】${props.analysis.summary}`)
  lines.push('')
  if (props.analysis.categories.length) {
    lines.push('【类别分布】')
    for (const c of props.analysis.categories) {
      lines.push(`  · ${c.label}${c.is_warning ? '（告警）' : ''} × ${c.count}，置信度 ${(c.avg_confidence * 100).toFixed(1)}%`)
    }
    lines.push('')
  }
  if (props.analysis.warning_details.length) {
    lines.push('【告警说明】')
    for (const w of props.analysis.warning_details) {
      lines.push(`  · ${w.label} × ${w.count}：${w.description}`)
    }
    lines.push('')
  }
  if (props.analysis.suggestions.length) {
    lines.push('【处置建议】')
    for (const s of props.analysis.suggestions) {
      lines.push(`  · ${s.label}：${s.advice}`)
    }
  }
  return lines.join('\n')
})

function copyReport() {
  emit('copy')
  navigator.clipboard?.writeText(reportText.value).catch(() => {})
}
</script>

<template>
  <div class="analysis" aria-label="检测分析报告">
    <!-- 概览卡片：严重度 + 环形占比 + 关键指标 -->
    <div class="analysis-overview" :class="severityClass">
      <div class="donut" :style="{ background: donut }" aria-hidden="true">
        <div class="donut-hole">
          <b>{{ analysis.total }}</b>
          <span>目标</span>
        </div>
      </div>
      <div class="overview-copy">
        <div class="sev-badge">{{ severityText }}</div>
        <p class="summary">{{ analysis.summary }}</p>
      </div>
      <div class="metrics">
        <div class="metric">
          <span>告警</span>
          <b :class="{ 'is-warn': analysis.warning_count }">{{ analysis.warning_count }}</b>
        </div>
        <div class="metric">
          <span>正常</span>
          <b>{{ analysis.normal_count }}</b>
        </div>
        <div class="metric">
          <span>平均置信度</span>
          <b>{{ (analysis.avg_confidence * 100).toFixed(1) }}%</b>
        </div>
      </div>
    </div>

    <!-- 类别分布条形图 -->
    <div v-if="analysis.categories.length" class="analysis-block">
      <h3 class="block-title">类别分布</h3>
      <ul class="bars">
        <li v-for="c in analysis.categories" :key="c.name" class="bar-row">
          <span class="bar-label" :title="c.name">
            {{ c.label }}
            <em v-if="c.is_warning" class="warn-tag">告警</em>
          </span>
          <div class="bar-track">
            <div
              class="bar-fill"
              :class="{ warn: c.is_warning }"
              :style="{ width: (c.count / maxCount) * 100 + '%' }"
            ></div>
          </div>
          <span class="bar-value">{{ c.count }}</span>
        </li>
      </ul>
    </div>

    <!-- 告警说明 -->
    <div v-if="analysis.warning_details.length" class="analysis-block">
      <h3 class="block-title">告警说明</h3>
      <ul class="detail-list">
        <li v-for="w in analysis.warning_details" :key="w.class_name" class="detail-item">
          <div class="detail-head">
            <strong>{{ w.label }}</strong>
            <span class="count-chip">× {{ w.count }}</span>
          </div>
          <p>{{ w.description }}</p>
        </li>
      </ul>
    </div>

    <!-- 处置建议 -->
    <div v-if="analysis.suggestions.length" class="analysis-block">
      <h3 class="block-title">处置建议</h3>
      <ul class="suggestions">
        <li v-for="(s, i) in analysis.suggestions" :key="s.class_name" class="suggestion-item">
          <span class="sug-index">{{ i + 1 }}</span>
          <div class="sug-body">
            <strong>{{ s.label }}</strong>
            <p>{{ s.advice }}</p>
          </div>
        </li>
      </ul>
    </div>

    <div class="analysis-actions">
      <button class="btn-quiet" type="button" @click="copyReport">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"
             stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <rect x="9" y="9" width="11" height="11" rx="2" />
          <path d="M5 15V5a2 2 0 0 1 2-2h10" />
        </svg>
        复制报告
      </button>
    </div>
  </div>
</template>

<style scoped>
.analysis {
  margin-top: var(--sp-4);
  padding: var(--sp-4);
  border: 1px solid var(--c-line);
  border-radius: var(--r-control);
  background: linear-gradient(180deg, var(--c-surface-soft), var(--c-surface));
  animation: rise-in var(--dur-base) var(--ease-out) both;
}

/* ---- 概览 ---- */
.analysis-overview {
  display: flex;
  align-items: center;
  gap: var(--sp-4);
  padding: var(--sp-4);
  background: var(--c-surface);
  border: 1px solid var(--c-line);
  border-radius: var(--r-sm);
  flex-wrap: wrap;
}

.donut {
  flex: none;
  width: 84px;
  height: 84px;
  border-radius: 50%;
  display: grid;
  place-items: center;
}
.donut-hole {
  width: 60px;
  height: 60px;
  border-radius: 50%;
  background: var(--c-surface);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 1px;
}
.donut-hole b { font-size: 20px; font-weight: 700; color: var(--c-ink); line-height: 1; }
.donut-hole span { font-size: 10px; color: var(--c-ink-3); }

.overview-copy {
  flex: 1;
  min-width: 180px;
}
.sev-badge {
  display: inline-block;
  padding: 2px 10px;
  font-size: 11px;
  font-weight: 650;
  border-radius: var(--r-chip);
  margin-bottom: var(--sp-2);
}
.sev-normal .sev-badge { color: var(--c-ok); background: var(--c-ok-soft); border: 1px solid var(--c-ok-line); }
.sev-warning .sev-badge { color: var(--c-warn-hover); background: var(--c-warn-soft); border: 1px solid var(--c-warn-line); }
.sev-critical .sev-badge { color: #fff; background: var(--c-warn); border: 1px solid var(--c-warn); }
.summary { margin: 0; font-size: 12.5px; line-height: 1.6; color: var(--c-ink-2); }

.metrics {
  display: flex;
  gap: var(--sp-4);
  flex: none;
}
.metric {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  min-width: 56px;
}
.metric span { font-size: 10.5px; color: var(--c-ink-3); }
.metric b { font-size: 18px; font-weight: 700; color: var(--c-ink); font-variant-numeric: tabular-nums; }
.metric b.is-warn { color: var(--c-warn); }

/* ---- 分块 ---- */
.analysis-block { margin-top: var(--sp-4); }
.block-title {
  margin: 0 0 var(--sp-3);
  font-size: 12px;
  font-weight: 650;
  letter-spacing: 0.04em;
  color: var(--c-ink-2);
  text-transform: uppercase;
}

/* ---- 条形图 ---- */
.bars { list-style: none; margin: 0; padding: 0; display: grid; gap: 10px; }
.bar-row {
  display: grid;
  grid-template-columns: 130px 1fr 28px;
  align-items: center;
  gap: var(--sp-3);
}
.bar-label {
  font-size: 12px;
  color: var(--c-ink-2);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  display: inline-flex;
  align-items: center;
  gap: 6px;
}
.warn-tag {
  font-size: 9.5px;
  font-weight: 650;
  color: var(--c-warn-hover);
  background: var(--c-warn-soft);
  border: 1px solid var(--c-warn-line);
  padding: 0 5px;
  border-radius: var(--r-chip);
}
.bar-track {
  height: 10px;
  background: var(--c-line);
  border-radius: var(--r-chip);
  overflow: hidden;
}
.bar-fill {
  height: 100%;
  border-radius: var(--r-chip);
  background: linear-gradient(90deg, var(--c-primary), #6b82e8);
  transition: width 0.5s var(--ease-out);
}
.bar-fill.warn { background: linear-gradient(90deg, var(--c-warn), #f0638a); }
.bar-value {
  font-size: 12px;
  font-weight: 650;
  color: var(--c-ink);
  text-align: right;
  font-variant-numeric: tabular-nums;
}

/* ---- 告警说明 ---- */
.detail-list { list-style: none; margin: 0; padding: 0; display: grid; gap: 8px; }
.detail-item {
  padding: var(--sp-3) var(--sp-4);
  background: var(--c-warn-soft);
  border: 1px solid var(--c-warn-line);
  border-radius: var(--r-sm);
}
.detail-head {
  display: flex;
  align-items: center;
  gap: var(--sp-2);
  margin-bottom: 4px;
}
.detail-head strong { font-size: 13px; font-weight: 650; color: var(--c-warn-hover); }
.count-chip {
  font-size: 10.5px;
  font-weight: 600;
  color: var(--c-warn-hover);
  background: #fff;
  border: 1px solid var(--c-warn-line);
  padding: 0 7px;
  border-radius: var(--r-chip);
}
.detail-item p { margin: 0; font-size: 12px; line-height: 1.6; color: var(--c-ink-2); }

/* ---- 处置建议 ---- */
.suggestions { list-style: none; margin: 0; padding: 0; display: grid; gap: 8px; }
.suggestion-item {
  display: flex;
  gap: var(--sp-3);
  padding: var(--sp-3) var(--sp-4);
  background: var(--c-surface);
  border: 1px solid var(--c-line);
  border-radius: var(--r-sm);
}
.sug-index {
  flex: none;
  width: 22px;
  height: 22px;
  display: grid;
  place-items: center;
  font-size: 11.5px;
  font-weight: 700;
  color: var(--c-primary);
  background: var(--c-primary-soft);
  border-radius: 50%;
}
.sug-body strong { font-size: 12.5px; font-weight: 650; color: var(--c-ink); }
.sug-body p { margin: 2px 0 0; font-size: 12px; line-height: 1.6; color: var(--c-ink-2); }

/* ---- 操作 ---- */
.analysis-actions {
  display: flex;
  justify-content: flex-end;
  margin-top: var(--sp-4);
}

@media (max-width: 560px) {
  .bar-row { grid-template-columns: 96px 1fr 24px; }
  .metrics { width: 100%; justify-content: space-around; }
}
</style>
