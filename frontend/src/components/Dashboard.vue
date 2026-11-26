<script setup lang="ts">
import { computed, ref } from 'vue'
import { useHistory } from '../store/history'

const history = useHistory()
const visible = ref(false)

// 概览指标
const metrics = computed(() => [
  { label: '累计检测', value: history.totalRuns, icon: 'run' },
  { label: '累计目标', value: history.totalTargets, icon: 'target' },
  { label: '累计告警', value: history.totalWarnings, icon: 'warn', warn: history.totalWarnings > 0 },
  {
    label: '告警率',
    value: history.totalTargets
      ? (history.totalWarnings / history.totalTargets) * 100
      : 0,
    icon: 'rate',
    percent: true,
    warn: history.totalWarnings > 0
  }
])

// 类别聚合（排序）
const classRows = computed(() => {
  return Object.values(history.byClass).sort((a, b) => b.count - a.count)
})

const maxClassCount = computed(() => Math.max(1, ...classRows.value.map((r) => r.count)))

// 近期检测趋势（最近 30 条，按时间顺序）
const trend = computed(() => {
  const recent = history.records.slice(-30)
  const max = Math.max(1, ...recent.map((r) => r.total))
  return recent.map((r, i) => {
    const d = new Date(r.time)
    const hh = String(d.getHours()).padStart(2, '0')
    const mm = String(d.getMinutes()).padStart(2, '0')
    const ss = String(d.getSeconds()).padStart(2, '0')
    return {
      id: r.id,
      label: `${hh}:${mm}:${ss}`,
      total: r.total,
      warning: r.warningCount,
      height: Math.max(6, (r.total / max) * 100)
    }
  })
})

const hasData = computed(() => history.totalRuns > 0)

function fmt(value: number, percent = false): string {
  if (percent) return `${value.toFixed(1)}%`
  return String(value)
}
</script>

<template>
  <section class="panel dashboard" aria-labelledby="dash-title">
    <div class="panel-head">
      <div class="head-copy">
        <h2 id="dash-title">数据可视化大屏</h2>
        <p>检测活动总览与类别分布统计</p>
      </div>
      <button class="btn-quiet" type="button" @click="visible = !visible">
        {{ visible ? '收起看板' : '展开看板' }}
      </button>
    </div>

    <div v-if="visible">
      <!-- 空状态 -->
      <div v-if="!hasData" class="empty">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.4"
             stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path d="M3 3v18h18" />
          <path d="m7 15 4-4 3 3 5-6" />
        </svg>
        <p>暂无检测数据，完成一次检测后这里会生成统计看板</p>
      </div>

      <template v-else>
        <!-- 指标卡 -->
        <div class="metric-grid">
          <div v-for="m in metrics" :key="m.label" class="metric-card" :class="{ warn: m.warn }">
            <span class="metric-label">{{ m.label }}</span>
            <strong class="metric-value">{{ fmt(m.value, m.percent) }}</strong>
          </div>
        </div>

        <div class="dash-columns">
          <!-- 类别分布 -->
          <div class="dash-card">
            <h3 class="dash-title">类别分布</h3>
            <ul class="class-bars">
              <li v-for="row in classRows" :key="row.label" class="class-row">
                <span class="class-name" :title="row.label">
                  {{ row.label }}
                  <em v-if="row.warning" class="warn-tag">告警</em>
                </span>
                <div class="class-track">
                  <div
                    class="class-fill"
                    :class="{ warn: row.warning }"
                    :style="{ width: (row.count / maxClassCount) * 100 + '%' }"
                  ></div>
                </div>
                <span class="class-count">{{ row.count }}</span>
              </li>
            </ul>
          </div>

          <!-- 检测趋势 -->
          <div class="dash-card">
            <h3 class="dash-title">近期检测趋势</h3>
            <div v-if="trend.length" class="trend-chart">
              <div v-for="t in trend" :key="t.id" class="trend-col" :title="`${t.label} · 目标 ${t.total} · 告警 ${t.warning}`">
                <div class="trend-bar-wrap">
                  <div class="trend-bar total" :style="{ height: t.height + '%' }"></div>
                  <div
                    v-if="t.warning"
                    class="trend-bar warn"
                    :style="{ height: Math.max(10, (t.warning / Math.max(1, t.total)) * t.height) + '%' }"
                  ></div>
                </div>
              </div>
            </div>
            <p class="trend-hint">每列代表一次检测，蓝=目标数，红=告警数（最近 30 次）</p>
          </div>
        </div>
      </template>
    </div>
  </section>
</template>

<style scoped>
.dashboard { margin-top: var(--sp-5); }

.empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: var(--sp-3);
  padding: var(--sp-8) var(--sp-4);
  color: var(--c-ink-3);
}
.empty svg { width: 40px; height: 40px; opacity: 0.6; }
.empty p { margin: 0; font-size: 12.5px; }

.metric-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: var(--sp-3);
}
.metric-card {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: var(--sp-4);
  background: var(--c-surface-soft);
  border: 1px solid var(--c-line);
  border-radius: var(--r-control);
  transition: transform var(--dur-fast) var(--ease-spring), box-shadow var(--dur-fast) var(--ease-out);
}
.metric-card:hover { transform: translateY(-2px); box-shadow: var(--shadow-card-hover); }
.metric-card.warn { background: var(--c-warn-soft); border-color: var(--c-warn-line); }
.metric-label { font-size: 11px; color: var(--c-ink-3); }
.metric-value { font-size: 26px; font-weight: 700; color: var(--c-ink); font-variant-numeric: tabular-nums; }
.metric-card.warn .metric-value { color: var(--c-warn); }

.dash-columns {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: var(--sp-4);
  margin-top: var(--sp-4);
}
.dash-card {
  padding: var(--sp-4);
  background: var(--c-surface-soft);
  border: 1px solid var(--c-line);
  border-radius: var(--r-control);
}
.dash-title {
  margin: 0 0 var(--sp-3);
  font-size: 12px;
  font-weight: 650;
  letter-spacing: 0.04em;
  color: var(--c-ink-2);
  text-transform: uppercase;
}

/* 类别条形图 */
.class-bars { list-style: none; margin: 0; padding: 0; display: grid; gap: 10px; }
.class-row {
  display: grid;
  grid-template-columns: 110px 1fr 30px;
  align-items: center;
  gap: var(--sp-3);
}
.class-name {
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
.class-track { height: 10px; background: var(--c-line); border-radius: var(--r-chip); overflow: hidden; }
.class-fill {
  height: 100%;
  border-radius: var(--r-chip);
  background: linear-gradient(90deg, var(--c-primary), #6b82e8);
  transition: width 0.5s var(--ease-out);
}
.class-fill.warn { background: linear-gradient(90deg, var(--c-warn), #f0638a); }
.class-count { font-size: 12px; font-weight: 650; color: var(--c-ink); text-align: right; font-variant-numeric: tabular-nums; }

/* 趋势图 */
.trend-chart {
  display: flex;
  align-items: flex-end;
  gap: 4px;
  height: 160px;
  padding: var(--sp-2) 0;
}
.trend-col {
  flex: 1;
  display: flex;
  align-items: flex-end;
  height: 100%;
}
.trend-bar-wrap {
  position: relative;
  width: 100%;
  height: 100%;
  display: flex;
  align-items: flex-end;
}
.trend-bar {
  width: 100%;
  border-radius: 3px 3px 0 0;
  transition: height 0.4s var(--ease-out);
}
.trend-bar.total {
  background: linear-gradient(180deg, #6b82e8, var(--c-primary));
  opacity: 0.9;
}
.trend-bar.warn {
  position: absolute;
  bottom: 0;
  background: var(--c-warn);
}
.trend-hint {
  margin: var(--sp-2) 0 0;
  font-size: 11px;
  color: var(--c-ink-3);
}

@media (max-width: 760px) {
  .metric-grid { grid-template-columns: repeat(2, 1fr); }
  .dash-columns { grid-template-columns: 1fr; }
}
</style>
