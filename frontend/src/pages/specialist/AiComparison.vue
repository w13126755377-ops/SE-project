<script setup lang="ts">
import { computed, onBeforeUnmount, ref, useId, watch } from 'vue'
import { ApiError } from '../../api/client'
import { askEnterpriseComparison, type ComparisonAnswer, type Score } from '../../api/scoring'

const props = defineProps<{ enterprises: Score[] }>()
const question = ref('')
const answer = ref<ComparisonAnswer>()
const answerParts = computed(() => answer.value?.answer.split(/(\[E\d+\])/) ?? [])
const error = ref('')
const loading = ref(false)
const evidencePrefix = `ai-evidence-${useId()}`
const highlightedId = ref('')
let pending: AbortController | undefined
let highlightTimer: ReturnType<typeof setTimeout> | undefined

function evidenceAnchor(id: string) {
  return `${evidencePrefix}-${id}`
}

function clearHighlight() {
  clearTimeout(highlightTimer)
  highlightedId.value = ''
}

function jumpToEvidence(id: string) {
  const card = document.getElementById(evidenceAnchor(id))
  if (!card) return

  clearHighlight()
  highlightedId.value = id
  card.focus({ preventScroll: true })
  const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    || document.documentElement.dataset.motion === 'reduced'
  card.scrollIntoView({ behavior: reduceMotion ? 'instant' : 'smooth', block: 'center', inline: 'nearest' })
  highlightTimer = setTimeout(clearHighlight, 1600)
}

watch(answer, clearHighlight)
watch(() => props.enterprises.map(item => item.enterprise_id).join(','), () => {
  pending?.abort()
  pending = undefined
  loading.value = false
  answer.value = undefined
  error.value = ''
})
onBeforeUnmount(() => {
  pending?.abort()
  clearHighlight()
})

async function submit() {
  const text = question.value.trim()
  if (!text || loading.value) return

  const controller = new AbortController()
  pending = controller
  loading.value = true
  answer.value = undefined
  error.value = ''
  try {
    const enterprises = props.enterprises.map(({ enterprise_id, target_segment }) => ({
      enterprise_id,
      target_segment,
    }))
    const result = await askEnterpriseComparison(enterprises, text, controller.signal)
    if (pending === controller) answer.value = result
  } catch (cause) {
    if (pending !== controller || controller.signal.aborted) return
    if (cause instanceof ApiError) error.value = cause.message
    else if (cause instanceof Error && cause.name === 'AbortError') {
      error.value = 'AI 对比请求超时，请重试。'
    } else error.value = '暂时无法完成 AI 对比，请重试。'
  } finally {
    if (pending === controller) {
      pending = undefined
      loading.value = false
    }
  }
}
</script>

<template>
  <details class="ai-compare">
    <summary>AI 对比</summary>
    <form class="ai-question" @submit.prevent="submit">
      <label for="enterprise-comparison-question">关于当前所选企业，你想比较什么？</label>
      <textarea
        id="enterprise-comparison-question"
        v-model="question"
        maxlength="500"
        rows="2"
        placeholder="例如，比较这几家企业的技术资质和生产基地。"
      />
      <button type="submit" :disabled="loading || !question.trim()">提问</button>
    </form>
    <p v-if="loading" class="ai-status" role="status">正在根据企业资料整理回答…</p>
    <p v-if="error" class="ai-status ai-error" role="alert">{{ error }}</p>
    <div v-if="answer" class="ai-result" aria-live="polite">
      <p class="ai-answer"><template v-for="(part, index) in answerParts" :key="index"><sup v-if="index % 2" class="ai-citation"><a
        :href="`#${evidenceAnchor(part.slice(1, -1))}`"
        :aria-label="`查看对比依据 ${part.slice(1, -1)}`"
        @click.prevent="jumpToEvidence(part.slice(1, -1))"
      >{{ part }}</a></sup><template v-else>{{ part }}</template></template></p>
      <h3 v-if="answer.evidence.length">对比依据</h3>
      <ul v-if="answer.evidence.length">
        <li
          v-for="item in answer.evidence"
          :id="evidenceAnchor(item.id)"
          :key="item.id"
          :class="{ 'ai-evidence-highlight': highlightedId === item.id }"
          tabindex="-1"
        >
          <strong>[{{ item.id }}] {{ item.enterprise_name }} · {{ item.label }}</strong>
          <p>{{ item.value }}</p>
          <a v-if="item.source_url" :href="item.source_url" target="_blank" rel="noopener noreferrer">
            查看资料来源 ↗
          </a>
        </li>
      </ul>
    </div>
  </details>
</template>

<style scoped>
.ai-compare {
  margin-top: 12px;
  padding: 10px 12px;
  border: 1px solid var(--color-icon);
  border-radius: 8px;
  background: var(--color-control);
}
.ai-compare summary {
  width: fit-content;
  color: var(--color-link);
  cursor: pointer;
  font-weight: 600;
}
.ai-question {
  display: grid;
  gap: 8px;
  margin-top: 12px;
}
.ai-question textarea {
  min-width: 0;
  padding: 8px 10px;
  border: 1px solid var(--color-border);
  border-radius: 6px;
  background: var(--color-surface);
  color: var(--color-text);
  font: inherit;
  resize: vertical;
}
.ai-question textarea::placeholder {
  color: var(--color-muted);
}
.ai-question button {
  justify-self: end;
  padding: 6px 16px;
  border-radius: 6px;
  background: var(--color-blue);
  color: white;
}
.ai-status,
.ai-result {
  margin-top: 12px;
  overflow-wrap: anywhere;
}
.ai-status {
  color: var(--color-muted);
}
.ai-error {
  color: var(--color-warning);
}
.ai-answer {
  white-space: pre-wrap;
  line-height: 1.7;
}
.ai-citation {
  color: var(--color-link);
  font-size: .72em;
  line-height: 0;
}
.ai-citation a {
  text-underline-offset: 2px;
}
.ai-result h3 {
  margin-top: 14px;
  color: var(--color-link);
  font-size: 14px;
  font-weight: 600;
}
.ai-result ul {
  display: grid;
  gap: 8px;
  padding: 0;
  list-style: none;
}
.ai-result li {
  padding: 8px 10px;
  border-radius: 6px;
  background: var(--color-surface);
}
.ai-result li.ai-evidence-highlight {
  background: color-mix(in srgb, var(--color-link) 12%, var(--color-surface));
  box-shadow: inset 0 0 0 2px var(--color-link);
}
.ai-result li p {
  margin: 4px 0;
  color: var(--color-muted);
}
.ai-result a {
  color: var(--color-link);
  text-decoration: underline;
}
</style>
