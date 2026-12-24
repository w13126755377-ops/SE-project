<script setup lang="ts">
import { computed } from 'vue'
import type { Score, Profile } from '../../api/scoring'
import FlipText from '../../components/FlipText.vue'
import UiIcon from '../../components/UiIcon.vue'
const props = defineProps<{
  score: Score
  profile?: Profile
  loading: boolean
  error: string
}>()
defineEmits<{ close: []; rules: [] }>()
const dim = (name: string) => props.profile?.dimensions[name]
const facts = computed(() => [
  ['成立年份', dim('基础信息')?.founded_year],
  ['员工规模', dim('经营规模')?.employee_scale],
  ['营收规模', dim('经营规模')?.revenue_scale],
  ['所在地', dim('地域布局')?.region],
])
const tech = computed(
  () =>
    dim('技术/资质')?.tech_qualifications as
      | { 专利数?: number; 资质?: string[] }
      | undefined,
)
function readable(value: unknown): string {
  if (value === null || value === undefined) return ''
  if (Array.isArray(value))
    return value.map(readable).filter(Boolean).join('、')
  if (typeof value === 'object')
    return Object.entries(value)
      .map(([key, v]) => `${key}：${readable(v)}`)
      .join('；')
  return String(value)
}
const locations = computed(() => {
  let value = dim('地域布局')?.production_bases
  if (typeof value === 'string') {
    try {
      value = JSON.parse(value)
    } catch {}
  }
  return (Array.isArray(value) ? value : [value]).map(readable).filter(Boolean)
})
const events = computed(() => {
  const raw = dim('投资动向')?.investment_events
  return Array.isArray(raw) ? (raw as Record<string, unknown>[]) : []
})
const sources = computed(() => [
  ...new Set(
    props.score.dimensions
      .map((d) => d.source_url)
      .filter((url): url is string => !!url && /^https?:\/\//.test(url)),
  ),
])
function eventTitle(event: Record<string, unknown>) {
  return (
    readable(event['事件']) ||
    [event['轮次'], event['金额']].map(readable).filter(Boolean).join(' · ') ||
    '投资记录'
  )
}
</script>
<template>
  <article class="enterprise-detail">
    <div class="detail-actions">
      <button
        class="close-detail"
        aria-label="关闭企业详情"
        @click="$emit('close')"
      >
        <span class="back-arrow" aria-hidden="true">←</span>
        返回检索结果
      </button>
      <button class="rule-entry motion-trigger" @click="$emit('rules')">
        <FlipText text="评分规则" />
      </button>
    </div>
    <header class="detail-section overview-module">
      <div class="overview">
        <div>
          <p class="eyebrow">{{ score.target_segment }}</p>
          <h1>{{ score.name }}</h1>
        </div>
        <div class="total">
          <strong>{{ score.total_score.toFixed(1) }}</strong>
          <p>考察评分</p>
          <p v-if="score.score_kind !== 'complete'">资料待补充 · 已有证据得分</p>
        </div>
      </div>
      <p v-if="loading" role="status" class="muted">正在读取企业画像…</p>
      <p v-if="error" role="alert">{{ error }}</p>
      <dl class="facts">
        <div v-for="[label, value] in facts" :key="String(label)">
          <dt>{{ label }}</dt>
          <dd>{{ value || '待补充' }}</dd>
        </div>
      </dl>
    </header>
    <section class="detail-section score-module">
      <h2><span class="module-icon"><UiIcon name="target" /></span>评分构成</h2>
      <p v-if="score.score_kind !== 'complete'" class="coverage-note">
        已评权重 {{ Math.round(score.coverage * 100) }}% · 分数范围
        {{ score.total_score.toFixed(1) }}–{{
          score.score_upper_bound.toFixed(1)
        }}
      </p>
      <div class="score-chart">
        <div class="chart-labels">
          <span>分项得分</span><span>权重</span><span>贡献分</span>
        </div>
        <div v-for="d in score.dimensions" :key="d.key" class="chart-row">
          <span class="dimension-name">{{ d.label }}</span>
          <div class="track">
            <div
              v-if="d.score !== null"
              class="bar"
              :style="{ width: `${d.score}%` }"
            ></div>
            <span class="bar-value">{{ d.score ?? '待补充' }}</span>
          </div>
          <span class="weight">{{ Math.round(d.weight * 100) }}%</span
          ><span class="contribution">{{ d.contribution ?? '—' }}</span>
        </div>
        <div class="chart-axis">
          <span>0</span><span>25</span><span>50</span><span>75</span
          ><span>100</span>
        </div>
      </div>
      <ul v-if="score.warnings.length" class="warnings">
        <li v-for="warning in score.warnings" :key="warning">{{ warning }}</li>
      </ul>
    </section>
    <section class="detail-section technical-module">
      <h2><span class="module-icon"><UiIcon name="award" /></span>技术资质</h2>
      <div class="technical">
        <dl class="patent-count">
          <dt><UiIcon name="document" />已收录专利数</dt>
          <dd>{{ tech?.专利数 ?? '—' }}</dd>
        </dl>
        <ul v-if="tech?.资质?.length" class="qualifications">
          <li v-for="q in tech.资质" :key="q"><span aria-hidden="true">✓</span>{{ q }}</li>
        </ul>
        <p v-else class="muted module-empty">资质资料待补充</p>
      </div>
    </section>
    <section class="detail-section investment-module">
      <h2><span class="module-icon"><UiIcon name="trend" /></span>投资动向</h2>
      <ol v-if="events.length" class="timeline">
        <li v-for="(event, i) in events" :key="i">
          <time>{{ readable(event['时间']) || '日期待补充' }}</time>
          <div class="event-content">
            <span class="event-marker" aria-hidden="true"></span>
            <h3>{{ eventTitle(event) }}</h3>
            <p
              v-if="event['事件'] && (event['轮次'] || event['金额'])"
              class="muted"
            >
              {{
                [event['轮次'], event['金额']]
                  .map(readable)
                  .filter(Boolean)
                  .join(' · ')
              }}
            </p>
            <p v-if="event['投资方']" class="muted">
              投资方：{{ readable(event['投资方']) }}
            </p>
          </div>
        </li>
      </ol>
      <p v-else class="muted module-empty">暂无已收录的投资事件</p>
    </section>
    <section v-if="locations.length" class="detail-section">
      <h2><span class="module-icon"><UiIcon name="pin" /></span>地域布局</h2>
      <ul class="location-list">
        <li v-for="(city, i) in locations" :key="i"><UiIcon name="pin" />{{ city }}</li>
      </ul>
    </section>
    <section class="detail-section">
      <h2><span class="module-icon"><UiIcon name="document" /></span>资料来源</h2>
      <a
        v-for="(url, i) in sources"
        :key="url"
        :href="url"
        target="_blank"
        rel="noopener noreferrer"
        class="source-link"
        >企业公开资料 {{ sources.length > 1 ? i + 1 : '' }} <span aria-hidden="true">↗</span></a
      >
      <p v-if="!sources.length" class="muted module-empty">来源链接待补充</p>
    </section>
  </article>
</template>
<style scoped>
.enterprise-detail {
  max-width: 1280px;
  margin: auto;
  padding: 116px 64px 120px;
  color: var(--color-text);
  min-height: 100svh;
}
.detail-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 64px;
}
.close-detail {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  background: var(--color-icon);
  color: var(--color-text);
  min-height: 44px;
  padding: 8px 14px;
  font-size: 15px;
  white-space: nowrap;
}
.back-arrow {
  font-size: 22px;
  line-height: 1;
}
.rule-entry {
  background: var(--color-blue);
  color: white;
  padding: 12px 24px;
  font-size: 16px;
  white-space: nowrap;
}
.overview {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 56px;
  align-items: center;
}
.eyebrow {
  display: inline-block;
  padding: 4px 10px;
  border-radius: 6px;
  background: var(--module-tint);
  color: var(--module-accent);
  font-size: 14px;
  font-weight: 600;
  margin-bottom: 12px;
}
.overview h1 {
  font-size: clamp(28px, 3vw, 42px);
  font-weight: 400;
  line-height: 1.5;
  max-width: 750px;
  overflow-wrap: anywhere;
}
.total {
  text-align: right;
}
.total strong {
  font-size: 76px;
  font-weight: 400;
  color: var(--color-blue);
  line-height: 1.2;
  font-variant-numeric: tabular-nums;
}
.total p {
  color: var(--color-muted);
  font-size: 14px;
  margin-top: 12px;
}
.facts {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  margin: 24px 0 0;
}
.facts > div {
  min-width: 0;
  padding: 14px;
  background: var(--color-control);
  border: 1px solid var(--color-icon);
  border-radius: 8px;
}
.facts dt {
  font-size: 15px;
  color: var(--color-muted);
}
.facts dd {
  font-size: 21px;
  margin: 14px 0 0;
  line-height: 1.6;
  overflow-wrap: anywhere;
}
.detail-section {
  --module-accent: var(--color-link);
  --module-tint: color-mix(in srgb, var(--module-accent) 9%, var(--color-surface));
  margin-top: 24px;
  padding: clamp(14px, 3vw, 32px);
  background: var(--color-surface);
  border: 1px solid var(--color-icon);
  border-radius: 12px;
}
.overview-module {
  margin-top: 0;
}
.technical-module {
  --module-accent: var(--color-success);
}
.investment-module {
  --module-accent: var(--color-warning);
}
.detail-section h2 {
  display: flex;
  align-items: center;
  gap: 12px;
  font-size: clamp(20px, 2.4vw, 26px);
  font-weight: 600;
  margin-bottom: 20px;
}
.module-icon {
  display: grid;
  flex: none;
  place-items: center;
  width: 36px;
  height: 36px;
  border-radius: 8px;
  background: var(--module-tint);
  color: var(--module-accent);
}
.module-icon svg {
  width: 21px;
  height: 21px;
}
.module-empty {
  padding: 12px 14px;
  background: var(--color-control);
  border-radius: 8px;
}
.coverage-note {
  font-size: 15px;
  color: var(--module-accent);
  margin-bottom: 16px;
}
.score-chart {
  background: var(--color-control);
  border: 1px solid var(--color-icon);
  border-radius: 8px;
  padding: 26px 24px 22px;
}
.chart-labels {
  display: grid;
  grid-template-columns: 1fr 64px 68px;
  gap: 24px;
  color: var(--color-muted);
  font-size: 14px;
  margin-bottom: 24px;
  text-align: right;
}
.chart-labels span:first-child {
  text-align: left;
}
.chart-row {
  display: grid;
  grid-template-columns: 150px minmax(0, 1fr) 64px 68px;
  align-items: center;
  gap: 24px;
  margin: 26px 0;
  font-size: 16px;
}
.dimension-name {
  line-height: 1.6;
}
.track {
  height: 28px;
  background: repeating-linear-gradient(
    to right,
    transparent 0,
    transparent calc(25% - 1px),
    var(--color-icon) 25%
  );
  position: relative;
}
.bar {
  height: 12px;
  position: absolute;
  top: 8px;
  background: var(--color-blue);
  transform-origin: left;
  animation: grow 0.9s var(--ease-out) both;
}
.bar-value {
  position: relative;
  float: right;
  padding: 4px;
  background: var(--color-control);
  min-width: 28px;
  text-align: right;
  font-variant-numeric: tabular-nums;
}
.weight,
.contribution {
  text-align: right;
  font-variant-numeric: tabular-nums;
}
.weight {
  color: var(--color-muted);
}
.bar-value,
.contribution {
  color: var(--module-accent);
  font-weight: 600;
}
.chart-axis {
  display: flex;
  justify-content: space-between;
  margin: 24px 180px 0 174px;
  color: var(--color-muted);
  font: 12px var(--font-mono);
}
.technical {
  display: grid;
  grid-template-columns: minmax(150px, 1fr) minmax(0, 3fr);
  gap: 14px;
}
.patent-count {
  margin: 0;
  padding: 16px;
  background: var(--module-tint);
  border-radius: 8px;
}
.patent-count dt {
  display: flex;
  align-items: center;
  gap: 8px;
  color: var(--color-muted);
}
.patent-count dt svg,
.location-list svg {
  flex: none;
  width: 17px;
  height: 17px;
  color: var(--module-accent);
}
.patent-count dd {
  color: var(--module-accent);
  font-size: clamp(28px, 4vw, 44px);
  font-weight: 600;
  margin: 6px 0 0;
}
.qualifications {
  display: grid;
  align-content: start;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 172px), 1fr));
  gap: 8px;
  margin: 0;
  padding: 0;
  list-style: none;
}
.qualifications li,
.location-list li {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 12px;
  background: var(--module-tint);
  border-radius: 8px;
  overflow-wrap: anywhere;
}
.qualifications li span {
  color: var(--module-accent);
  font-weight: 600;
}
.muted {
  color: var(--color-muted);
  line-height: 1.8;
}
.timeline {
  list-style: none;
  padding: 12px 0 0;
  margin: 0;
}
.timeline li {
  display: grid;
  grid-template-columns: 110px minmax(0, 1fr);
  gap: 32px;
}
.timeline time {
  font: 14px var(--font-mono);
  color: var(--module-accent);
  padding-top: 5px;
  line-height: 1.8;
}
.event-content {
  --marker-center: 12px;
  position: relative;
  padding: 0 0 60px 40px;
  min-height: 128px;
}
.timeline li:not(:last-child) .event-content::before {
  content: '';
  position: absolute;
  left: 4px;
  top: var(--marker-center);
  height: 100%;
  width: 1px;
  background: var(--color-rule-dark);
}
.event-marker {
  position: absolute;
  left: 0;
  top: var(--marker-center);
  transform: translateY(-50%);
  width: 9px;
  height: 9px;
  background: var(--module-accent);
  z-index: 1;
}
.event-content h3 {
  font-size: 18px;
  font-weight: 400;
  line-height: 1.9;
  max-width: 700px;
  overflow-wrap: anywhere;
}
.event-content p {
  margin-top: 16px;
  font-size: 15px;
  line-height: 1.9;
}
.location-list {
  list-style: none;
  padding: 0;
  display: flex;
  flex-wrap: wrap;
  margin: 0;
  gap: 8px;
}
.warnings {
  font-size: 15px;
  line-height: 1.8;
  color: var(--color-warning);
  background: var(--color-warning-surface);
  padding: 10px 14px 10px 30px;
  margin: 16px 0 0;
  border-radius: 8px;
}
.source-link {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 14px;
  background: var(--color-control);
  border-radius: 8px;
  color: var(--module-accent);
  font-size: 15px;
}
.source-link + .source-link {
  margin-top: 8px;
}
.source-link:hover {
  background: var(--module-tint);
  text-decoration: underline;
}
@keyframes grow {
  from {
    transform: scaleX(0);
  }
  to {
    transform: scaleX(1);
  }
}
@media (max-width: 900px) {
  .enterprise-detail {
    padding: 110px 28px 80px;
  }
  .overview {
    gap: 24px;
  }
  .total strong {
    font-size: 56px;
  }
  .chart-row {
    grid-template-columns: 120px minmax(0, 1fr) 40px 44px;
    gap: 12px;
  }
  .chart-axis {
    margin-left: 132px;
    margin-right: 108px;
  }
  .score-chart {
    padding: 24px 16px;
  }
  .chart-labels {
    grid-template-columns: 1fr 40px 44px;
    gap: 12px;
  }
}
@media (max-width: 600px) {
  .enterprise-detail {
    padding-inline: 20px;
  }
  .overview {
    grid-template-columns: 1fr;
  }
  .total {
    text-align: left;
  }
  .facts {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .detail-actions {
    margin-bottom: 40px;
  }
  .rule-entry {
    padding-inline: 14px;
  }
  .technical {
    grid-template-columns: 1fr;
  }
  .timeline li {
    grid-template-columns: 82px minmax(0, 1fr);
    gap: 16px;
  }
  .timeline time {
    font-size: 14px;
  }
  .event-content {
    padding-left: 26px;
  }
  .event-content h3 {
    font-size: 16px;
  }
  .chart-row {
    grid-template-columns: minmax(0, 1fr) 40px 48px;
    gap: 6px 12px;
    margin: 18px 0;
    font-size: 13px;
  }
  .chart-labels {
    grid-template-columns: minmax(0, 1fr) 40px 48px;
    margin-bottom: 16px;
    font-size: 12px;
  }
  .chart-axis {
    margin-left: 0;
    margin-right: 112px;
  }
  .dimension-name {
    grid-column: 1 / -1;
    font-size: 14px;
  }
  .score-chart {
    padding: 20px 12px;
  }
  .bar-value {
    font-size: 12px;
    min-width: 24px;
  }
  .facts dd {
    font-size: 18px;
  }
}
</style>
