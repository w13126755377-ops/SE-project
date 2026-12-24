import { describe, expect, it } from 'vitest'
import type { Score } from '../../api/scoring'
import { useEnterpriseSelection } from './useEnterpriseSelection'

function memoryStorage(initial: string | null = null) {
  let saved = initial
  return { getItem: () => saved, setItem: (_key: string, value: string) => { saved = value } }
}

function company(id: number, segment = '芯片设计'): Score {
  return { enterprise_id: id, name: `企业${id}`, target_segment: segment,
    total_score: 60 + id, score_upper_bound: 80 + id, coverage: .85,
    score_kind: 'evidence_lower_bound', dimensions: [], missing_dimensions: ['activity'],
    warnings: [], rule_version: '0.1.0', as_of: '2026-11-29' }
}

describe('specialist selections', () => {
  it('retains selected company data when search results are replaced', () => {
    const selection = useEnterpriseSelection(memoryStorage())
    let results = [company(1), company(2)]
    selection.toggleCompare(results[0]!)
    results = [company(3, '半导体设备')]
    selection.toggleCompare(results[0]!)
    expect(selection.compareIds.value).toEqual([1, 3])
    expect(selection.compareItems.value.map(c => [c.name, c.total_score])).toEqual([['企业1', 61], ['企业3', 63]])
  })

  it('limits comparison to three, explains the limit, and supports individual removal', () => {
    const selection = useEnterpriseSelection(memoryStorage())
    for (const id of [1, 2, 3, 4]) selection.toggleCompare(company(id))
    expect(selection.compareIds.value).toEqual([1, 2, 3])
    expect(selection.compareNotice.value).toContain('最多对比 3 家')
    selection.removeCompare(2)
    expect(selection.compareNotice.value).toBe('')
    selection.toggleCompare(company(4))
    expect(selection.compareIds.value).toEqual([1, 3, 4])
    selection.toggleCompare(company(1))
    expect(selection.compareIds.value).toEqual([3, 4])
    selection.clearCompare()
    expect(selection.compareItems.value).toEqual([])
  })

  it('restores favorites after page recreation and persists removal', () => {
    const storage = memoryStorage()
    const first = useEnterpriseSelection(storage)
    first.toggleFavorite(9)
    first.toggleFavorite(40)
    const next = useEnterpriseSelection(storage)
    expect([...next.favorites.value]).toEqual([9, 40])
    next.toggleFavorite(9)
    expect([...useEnterpriseSelection(storage).favorites.value]).toEqual([40])
  })

  it('recovers from a damaged cache and rejects invalid saved IDs', () => {
    expect(useEnterpriseSelection(memoryStorage('{invalid')).favorites.value.size).toBe(0)
    const selection = useEnterpriseSelection(memoryStorage('[9,9,-1,0,"40",null,1.5]'))
    expect([...selection.favorites.value]).toEqual([9])
  })

  it('keeps current-page favorites usable when browser storage is blocked', () => {
    const storage = { getItem: () => { throw new Error('blocked') }, setItem: () => { throw new Error('blocked') } }
    const selection = useEnterpriseSelection(storage)
    selection.toggleFavorite(9)
    expect(selection.favorites.value.has(9)).toBe(true)
    expect(selection.favoriteNotice.value).toContain('浏览器未能保存收藏')
    selection.toggleFavorite(9)
    expect(selection.favorites.value.has(9)).toBe(false)
  })
})
