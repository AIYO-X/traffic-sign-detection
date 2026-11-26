<script setup lang="ts">
import { computed } from 'vue'
import type { Detection } from '../types/detection'

const props = defineProps<{
  detections: Detection[]
}>()

interface Stat { name: string; label: string; group: 'sign' | 'road'; count: number; warning: boolean }

const stats = computed<Stat[]>(() => {
  const map = new Map<string, Stat>()
  for (const d of props.detections) {
    const entry = map.get(d.class_name) ?? {
      name: d.class_name,
      label: d.label || d.class_name,
      group: d.group || 'sign',
      count: 0,
      warning: d.is_warning
    }
    entry.count += 1
    map.set(d.class_name, entry)
  }
  return [...map.values()].sort((a, b) => b.count - a.count)
})

const signStats = computed(() => stats.value.filter(s => s.group === 'sign'))
const roadStats = computed(() => stats.value.filter(s => s.group === 'road'))

const total = computed(() => stats.value.reduce((sum, s) => sum + s.count, 0))
const warnings = computed(() => stats.value.filter(s => s.warning).reduce((sum, s) => sum + s.count, 0))
</script>

<template>
  <div v-if="stats.length" class="stats" aria-label="类别数量统计">
    <div class="stats-head">
      <h3>类别统计</h3>
      <div class="stats-total">
        <span>总计 <b>{{ total }}</b></span>
        <span class="sep" aria-hidden="true"></span>
        <span :class="{ 'is-warn': warnings }">告警 <b>{{ warnings }}</b></span>
      </div>
    </div>

    <!-- 交通标识 -->
    <div v-if="signStats.length" class="group">
      <h4 class="group-title">交通标识</h4>
      <div class="chips">
        <span v-for="item in signStats" :key="item.name" class="chip" :class="{ warning: item.warning }">
          <span class="chip-dot" aria-hidden="true"></span>
          {{ item.label }}
          <b>×{{ item.count }}</b>
        </span>
      </div>
    </div>

    <!-- 道路元素 -->
    <div v-if="roadStats.length" class="group">
      <h4 class="group-title">道路元素</h4>
      <div class="chips">
        <span v-for="item in roadStats" :key="item.name" class="chip" :class="{ warning: item.warning }">
          <span class="chip-dot road" aria-hidden="true"></span>
          {{ item.label }}
          <b>×{{ item.count }}</b>
        </span>
      </div>
    </div>
  </div>
</template>

<style scoped>
.stats {
  margin-top: var(--sp-4);
  padding: var(--sp-4);
  border: 1px solid var(--c-line);
  border-radius: var(--r-control);
  background: var(--c-surface-soft);
  animation: rise-in var(--dur-base) var(--ease-out) both;
}
.stats-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: var(--sp-2);
  margin-bottom: var(--sp-3);
}
.stats-head h3 {
  margin: 0;
  font-size: 12px;
  font-weight: 650;
  letter-spacing: 0.04em;
  color: var(--c-ink-2);
}
.stats-total {
  display: flex;
  align-items: center;
  gap: var(--sp-2);
  font-size: 11px;
  color: var(--c-ink-3);
}
.stats-total b { font-size: 12px; font-weight: 650; color: var(--c-ink); }
.stats-total .is-warn b { color: var(--c-warn); }
.stats-total .sep { width: 1px; height: 11px; background: var(--c-line-strong); }

.group { margin-top: var(--sp-3); }
.group:first-of-type { margin-top: 0; }
.group-title {
  margin: 0 0 7px;
  font-size: 11px;
  font-weight: 650;
  letter-spacing: 0.04em;
  color: var(--c-ink-3);
}
.chips { display: flex; flex-wrap: wrap; gap: 7px; }
.chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 5px 10px;
  font-size: 11.5px;
  color: #0b7a6f;
  background: var(--c-ok-soft);
  border: 1px solid var(--c-ok-line);
  border-radius: var(--r-chip);
  transition: transform var(--dur-fast) var(--ease-spring), box-shadow var(--dur-fast) var(--ease-out);
}
.chip:hover { transform: translateY(-1px); box-shadow: 0 3px 8px rgba(15, 155, 142, 0.14); }
.chip b { font-family: var(--font-mono); font-size: 10.5px; font-weight: 600; }
.chip-dot { width: 5px; height: 5px; border-radius: 50%; background: var(--c-ok); }
.chip-dot.road { background: var(--c-primary); }
.chip.warning { color: var(--c-warn-hover); background: var(--c-warn-soft); border-color: var(--c-warn-line); }
.chip.warning:hover { box-shadow: 0 3px 8px rgba(225, 29, 72, 0.14); }
.chip.warning .chip-dot { background: var(--c-warn); }
</style>
