import { request, type Enterprise } from './client'
import type { Profile, Score } from './scoring'

export interface Task {
  shortboard_id: string; link_node: string; gap_type: string; gap_desc: string
  basis_source: string; candidate_count: number; plan_done_count: number
}
export interface Plan {
  plan_id: string; enterprise_id: number; shortboard_id: string
  status: string; generator: string; created_at: string; template_id: string
  context_ref: { enterprise_name?: string; target_segment?: string }
  review: { reviewer?: string; reviewed_at?: string; comment?: string }
  plan: {
    highlights: string[]; negotiation_points: string[]
    matched_policies: { policy_id: number; name: string; clause: string; match_reason: string; source?: string }[]
    action_steps: { stage: string; actions: string[]; owner_suggest: string; timeline: string }[]
  }
}
export const getTasks = (signal?: AbortSignal) => request<Task[]>('/planning/shortboards', { signal })
export const getCandidates = (id: string, signal?: AbortSignal) => request<{ items: Enterprise[] }>('/planning/candidates?shortboard_id=' + encodeURIComponent(id), { signal })
export const getPlans = (signal?: AbortSignal) => request<{ items: Plan[] }>('/plans', { signal })
export const getCandidateDetail = async (id: number, segment: string, signal?: AbortSignal) => {
  const [profile, score] = await Promise.all([
    request<Profile>(`/enterprises/${id}/profile`, { signal }),
    request<Score>(`/enterprises/${id}/score?target_segment=${encodeURIComponent(segment)}`, { signal }),
  ])
  return { profile, score }
}
export const generatePlan = (id: number, task: string) => request<Plan>('/plans/generate', {
  method: 'POST', headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ enterprise_id: id, shortboard_id: task, mode: 'template' }),
})
export const reviewPlan = (id: string, action: string, comment: string) => request<Plan>(`/plans/${encodeURIComponent(id)}/status`, {
  method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ action, comment }),
})
export const exportPlan = (id: string) => request<{ markdown: string }>(`/plans/${encodeURIComponent(id)}/export`)
