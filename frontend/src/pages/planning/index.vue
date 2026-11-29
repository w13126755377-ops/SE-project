<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import type { Enterprise } from '../../api/client'
import type { Profile, Score } from '../../api/scoring'
import { getSegments, getCandidates, getPlans, getCandidateDetail, generatePlan, reviewPlan, exportPlan, getPolicies, type Segment, type Plan, type Policy } from '../../api/planning'

const route = useRoute(), router = useRouter()
const segments = ref<Segment[]>([]), segment = ref(''), candidates = ref<Enterprise[]>([]), plans = ref<Plan[]>([]), policies = ref<Policy[]>([])
const selected = ref<Enterprise>(), profile = ref<Profile>(), score = ref<Score>(), activePlan = ref<Plan>()
const loading = ref(false), detailLoading = ref(false), busy = ref(false), error = ref(''), comment = ref('')
const labels: Record<string, string> = { draft: '草稿', in_review: '待核验', finalized: '已定稿', archived: '已归档' }
let controller: AbortController | undefined, detailController: AbortController | undefined
let disposed = false

async function load() {
  controller?.abort()
  const current = controller = new AbortController()
  loading.value = true; error.value = ''
  selected.value = undefined; profile.value = undefined; score.value = undefined
  detailController?.abort()
  try {
    const [segList, ledger, pols] = await Promise.all([getSegments(current.signal), getPlans(current.signal), getPolicies(current.signal)])
    if (current.signal.aborted) return
    segments.value = segList; plans.value = ledger.items; policies.value = pols.items
    const requested = typeof route.query.segment === 'string' ? route.query.segment : ''
    segment.value = requested
      ? (segList.find(s => s.segment === requested)?.segment || '')
      : (segList.find(s => s.segment === segment.value)?.segment || segList[0]?.segment || '')
    candidates.value = segment.value ? (await getCandidates(segment.value, current.signal)).items : []
    if (current.signal.aborted) return
    const id = Number(route.query.enterprise_id)
    const item = candidates.value.find(e => e.id === id)
    if (item) void inspect(item)
  } catch (e) { if (!current.signal.aborted) error.value = e instanceof Error ? e.message : '无法读取规划数据' }
  finally { if (!current.signal.aborted) loading.value = false }
}

async function chooseSegment() {
  await router.replace({ path: '/planning', query: { segment: segment.value } })
}

async function inspect(item: Enterprise) {
  detailController?.abort()
  const current = detailController = new AbortController()
  selected.value = item; profile.value = undefined; score.value = undefined
  detailLoading.value = true; error.value = ''
  try {
    const result = await getCandidateDetail(item.id, segment.value, current.signal)
    if (!current.signal.aborted) { profile.value = result.profile; score.value = result.score }
  } catch (e) { if (!current.signal.aborted) error.value = e instanceof Error ? e.message : '无法读取企业信息' }
  finally { if (!current.signal.aborted) detailLoading.value = false }
}

async function act(action: () => Promise<void>) {
  if (busy.value) return
  busy.value = true; error.value = ''
  try { await action() }
  catch (e) { if (!disposed) error.value = e instanceof Error ? e.message : '操作失败，请重试' }
  finally { if (!disposed) busy.value = false }
}

async function generate() {
  if (!selected.value || !segment.value) return
  const id = selected.value.id, currentSegment = segment.value
  await act(async () => {
    const plan = await generatePlan(id, currentSegment)
    if (disposed) return
    activePlan.value = plan; comment.value = ''
    plans.value = (await getPlans()).items
  })
}

async function review(action: string) {
  if (!activePlan.value) return
  if (action === 'reject' && !comment.value.trim()) { error.value = '驳回前请填写核验意见'; return }
  const id = activePlan.value.plan_id
  await act(async () => {
    const updated = await reviewPlan(id, action, comment.value.trim())
    if (disposed) return
    activePlan.value = updated
    plans.value = (await getPlans()).items
  })
}

async function download() {
  if (!activePlan.value) return
  const id = activePlan.value.plan_id
  await act(async () => {
    const data = await exportPlan(id)
    if (disposed) return
    const url = URL.createObjectURL(new Blob([data.markdown], { type: 'text/markdown;charset=utf-8' }))
    const link = document.createElement('a'); link.href = url; link.download = `${id}.md`; link.click()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  })
}

const statusFilter = ref('')
const filteredPlans = computed(() => statusFilter.value ? plans.value.filter(p => p.status === statusFilter.value) : plans.value)

function hasPlan(id: number) {
  return plans.value.some(p => p.enterprise_id === id && p.target_segment === segment.value)
}

async function batchGenerate() {
  if (!segment.value || !candidates.value.length || busy.value) return
  const todo = candidates.value.filter(c => !hasPlan(c.id))
  if (!todo.length) { error.value = '当前环节候选企业都已有方案草稿'; return }
  busy.value = true; error.value = ''
  try {
    for (const c of todo) await generatePlan(c.id, segment.value)
    plans.value = (await getPlans()).items
  } catch (e) {
    if (!disposed) error.value = e instanceof Error ? e.message : '批量生成失败'
  } finally {
    busy.value = false
  }
}

watch(() => route.fullPath, load, { immediate: true })
onBeforeUnmount(() => { disposed = true; controller?.abort(); detailController?.abort() })
</script>

<template>
  <section class="planning">
    <header><div><p class="eyebrow">PLANNING</p><h1>规划专班</h1><p>围绕目标环节，核对企业资料与政策，形成招商方案。</p></div><button :disabled="loading || busy" @click="load">刷新数据</button></header>
    <p class="notice">中期演示：方案使用规则模板，提交核验后可定稿。本次台账保存在服务内存中，后端重启后清空；审核操作暂未接入账号体系。</p>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <p v-if="loading" role="status">正在读取目标环节与企业…</p>
    <template v-else>
      <div class="workspace">
        <aside class="panel"><h2>① 目标环节</h2><p class="muted">选择要生成招商方案的目标产业环节。</p>
          <p v-if="!segments.length">暂无环节字典数据。</p>
          <label v-else>选择环节<select v-model="segment" :disabled="busy" @change="chooseSegment"><option v-for="s in segments" :key="s.segment" :value="s.segment">{{ s.segment }}</option></select></label>
          <template v-if="segment"><p class="muted">候选企业 {{ candidates.length }} 家</p><p class="muted">{{ segments.find(s => s.segment === segment)?.definition || '' }}</p></template>
        </aside>
        <section class="panel"><h2>② 候选企业 <small>{{ candidates.length }} 家</small></h2>
          <p v-if="!candidates.length">该环节暂无候选样本。</p>
          <div v-else class="companies-header"><button class="batch-btn" :disabled="busy" @click="batchGenerate">{{ busy ? '批量生成中…' : '批量生成方案' }}</button></div>
          <div class="companies"><button v-for="item in candidates" :key="item.id" :class="{ chosen: selected?.id === item.id }" :disabled="busy" @click="inspect(item)"><strong>{{ item.name }}</strong><span>{{ item.region }} · {{ item.chain_segment }}</span><span v-if="hasPlan(item.id)" class="has-plan">✓ 已生成方案</span></button></div>
        </section>
      </div>
      <section v-if="selected" class="panel details"><h2>{{ selected.name }}</h2>
        <p v-if="detailLoading" role="status">正在核对画像与评分…</p>
        <template v-else-if="profile && score">
          <p>考察优先级：{{ score.total_score }}–{{ score.score_upper_bound }} 分；资料覆盖度 {{ Math.round(score.coverage * 100) }}%。</p>
          <p class="muted">规则 {{ score.rule_version }} · 评估日 {{ score.as_of }}；分数区间反映缺失资料，不代表落地成功概率。</p>
          <p v-if="profile.missing_dims.length">待补资料：{{ profile.missing_dims.join('、') }}</p>
          <details><summary>画像字段与来源</summary><pre>{{ JSON.stringify(profile.dimensions, null, 2) }}</pre></details>
          <button class="primary" :disabled="busy" @click="generate">{{ busy ? '正在处理…' : '生成方案草稿' }}</button>
        </template>
        <button v-else @click="inspect(selected)">重试读取企业资料</button>
      </section>
      <section v-if="activePlan" class="panel plan"><header><h2>{{ activePlan.context_ref.enterprise_name }} · 方案</h2><button :disabled="busy" @click="activePlan = undefined">收起</button></header>
        <p class="notice">模板生成 · {{ labels[activePlan.status] }} · {{ activePlan.template_id }}。请核对事实、政策适用条件与来源。</p>
        <h3>推介要点</h3><ul><li v-for="(line, i) in activePlan.plan.highlights" :key="i">{{ line }}</li></ul>
        <h3>匹配政策</h3><p v-if="!activePlan.plan.matched_policies.length">暂无匹配政策，不生成虚构条款。</p>
        <article v-for="p in activePlan.plan.matched_policies" :key="p.policy_id"><h4>{{ p.name }}</h4><p>{{ p.clause }}</p><p>{{ p.match_reason }}</p><a v-if="p.source && /^https?:\/\//.test(p.source)" :href="p.source" target="_blank" rel="noopener noreferrer">查看政策来源 ↗</a></article>
        <h3>谈判建议</h3><ul><li v-for="(line, i) in activePlan.plan.negotiation_points" :key="i">{{ line }}</li></ul>
        <h3>行动建议</h3><article v-for="(step, i) in activePlan.plan.action_steps" :key="i"><h4>{{ step.stage }}</h4><p>{{ step.actions.join('；') }}</p><p class="muted">建议责任：{{ step.owner_suggest }} · 建议时间：{{ step.timeline }}</p></article>
        <p v-if="activePlan.review.reviewed_at">核验记录：{{ activePlan.review.reviewer }} · {{ activePlan.review.reviewed_at }} · {{ activePlan.review.comment }}</p>
        <label v-if="activePlan.status === 'in_review'">核验意见<textarea v-model="comment" :disabled="busy" placeholder="驳回时必填" /></label>
        <div class="actions"><button v-if="activePlan.status === 'draft'" :disabled="busy" @click="review('submit')">提交核验</button><template v-if="activePlan.status === 'in_review'"><button :disabled="busy" @click="review('finalize')">采纳定稿</button><button :disabled="busy" @click="review('reject')">驳回修改</button></template><button :disabled="busy" @click="download">导出 Markdown</button></div>
      </section>
      <section class="panel ledger"><h2>方案台账 <small>{{ filteredPlans.length }}/{{ plans.length }}</small></h2><p v-if="!plans.length">还没有方案。选择候选企业后生成草稿。</p>
        <div v-else class="ledger-filters"><button v-for="opt in ['', 'draft', 'in_review', 'finalized', 'archived']" :key="opt" :class="{ on: statusFilter === opt }" @click="statusFilter = opt">{{ opt === '' ? '全部' : labels[opt] }}</button></div>
        <div v-if="plans.length" class="table-scroll"><table><thead><tr><th>方案编号</th><th>企业</th><th>环节</th><th>状态</th><th>生成时间</th><th></th></tr></thead><tbody><tr v-for="p in filteredPlans" :key="p.plan_id"><td>{{ p.plan_id }}</td><td>{{ p.context_ref.enterprise_name || p.enterprise_id }}</td><td>{{ p.context_ref.target_segment }}</td><td>{{ labels[p.status] || p.status }}</td><td>{{ p.created_at }}</td><td><button :disabled="busy" @click="activePlan = p; comment = ''">查看</button></td></tr></tbody></table></div>
      </section>
      <section class="panel policies"><h2>③ 政策库 <small>{{ policies.length }} 条</small></h2>
        <p v-if="!policies.length" class="muted">暂无政策数据。</p>
        <div v-else class="policy-list">
          <details v-for="p in policies" :key="p.id" class="policy-item">
            <summary>{{ p.title }} <span class="muted">{{ p.policy_type }} · {{ p.region }}</span></summary>
            <p class="muted">发布机构：{{ p.issuer }} · 发布日期：{{ p.publish_date || '—' }}</p>
            <p v-if="p.eligibility">适用条件：{{ p.eligibility }}</p>
            <p>{{ p.content }}</p>
            <a v-if="p.source_url && /^https?:\/\//.test(p.source_url)" :href="p.source_url" target="_blank" rel="noopener noreferrer">查看政策来源 ↗</a>
          </details>
        </div>
      </section>
    </template>
  </section>
</template>

<style scoped>
.planning{max-width:1440px;margin:auto;padding:120px 40px 80px;color:#f4f5f7}header{display:flex;justify-content:space-between;align-items:center;gap:24px}h1{font-size:42px;margin:12px 0}h2{font-size:24px;margin:0 0 24px}h3{margin-top:32px}p,li{line-height:1.8}p{margin:10px 0}small,.muted{color:#aab4c1;font-size:14px}.eyebrow{color:#5986fa;letter-spacing:.12em}.notice{padding:16px;border-left:3px solid #5986fa;background:#15191f;color:#c6ccd7}.error{padding:16px;border:1px solid #e7b66c;color:#e7b66c}.workspace{display:grid;grid-template-columns:320px 1fr;gap:24px;margin-top:32px}.panel{background:#131518;padding:28px;border:1px solid #343940}.details,.ledger,.plan,.policies{margin-top:24px}button,select,textarea{font:inherit;color:inherit;background:#1c2129;border:1px solid #475161;padding:12px;cursor:pointer}button:hover,button.chosen{border-color:#5986fa}button:disabled{opacity:.5;cursor:wait}select,textarea{display:block;width:100%;margin:12px 0;box-sizing:border-box}textarea{min-height:90px}a{color:#8cabff}.companies{display:grid;gap:12px;max-height:420px;overflow:auto}.companies button{text-align:left}.companies span{display:block;margin-top:8px;color:#aab4c1;font-size:14px}.companies-header{margin-bottom:12px}.batch-btn{background:#315bcc;color:#fff}.has-plan{color:#7fd0a0}.ledger-filters{display:flex;gap:8px;margin-bottom:16px}.ledger-filters button{background:#1c2129;border:1px solid #475161;color:#aab4c1;padding:6px 12px;cursor:pointer}.ledger-filters button.on{border-color:#5986fa;color:#fff}.primary{margin-top:20px;background:#315bcc}.table-scroll{overflow:auto}table{border-collapse:collapse;width:100%;font-size:14px}td,th{text-align:left;padding:12px;border-bottom:1px solid #343940;white-space:nowrap}pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:13px;line-height:1.6}article{border-top:1px dotted #475161;padding:12px 0}.policy-list{display:grid;gap:8px}.policy-item{border-top:1px dotted #475161;padding:12px 0}.policy-item summary{cursor:pointer;font-weight:600}.actions{display:flex;gap:12px;flex-wrap:wrap;margin-top:20px}@media(max-width:800px){.planning{padding:100px 20px 40px}.workspace{grid-template-columns:1fr}header{align-items:flex-start;flex-direction:column}.panel{padding:20px}}
</style>
