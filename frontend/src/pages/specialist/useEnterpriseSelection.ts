import { computed, ref } from 'vue'
import type { Score } from '../../api/scoring'

const FAVORITES_KEY = 'investment-platform:specialist:favorites:v1'
type FavoriteStorage = Pick<Storage, 'getItem' | 'setItem'>

function browserStorage(): FavoriteStorage | undefined {
  try { return typeof window === 'undefined' ? undefined : window.localStorage }
  catch { return undefined }
}

export function useEnterpriseSelection(storage = browserStorage()) {
  const favorites = ref(new Set<number>())
  try {
    const stored: unknown = JSON.parse(storage?.getItem(FAVORITES_KEY) ?? '[]')
    if (Array.isArray(stored)) {
      favorites.value = new Set(stored.filter((id): id is number =>
        typeof id === 'number' && Number.isSafeInteger(id) && id > 0))
    }
  } catch { /* An invalid or unavailable cache must not block enterprise search. */ }

  // Keep selected results independently of the current filtered page.
  const compareItems = ref<Score[]>([])
  const compareIds = computed(() => compareItems.value.map(item => item.enterprise_id))
  const compareNotice = ref('')
  const favoriteNotice = ref('')

  function removeCompare(id: number) {
    compareItems.value = compareItems.value.filter(item => item.enterprise_id !== id)
    compareNotice.value = ''
  }

  function toggleCompare(item: Score) {
    if (compareIds.value.includes(item.enterprise_id)) removeCompare(item.enterprise_id)
    else if (compareItems.value.length >= 3) compareNotice.value = '最多对比 3 家企业，请先移除一家后再添加。'
    else {
      compareItems.value.push(item)
      compareNotice.value = ''
    }
  }

  function clearCompare() {
    compareItems.value = []
    compareNotice.value = ''
  }

  function toggleFavorite(id: number) {
    const next = new Set(favorites.value)
    next.has(id) ? next.delete(id) : next.add(id)
    favorites.value = next
    try {
      if (!storage) throw new Error('Storage unavailable')
      storage.setItem(FAVORITES_KEY, JSON.stringify([...next]))
      favoriteNotice.value = ''
    } catch {
      favoriteNotice.value = '浏览器未能保存收藏，当前页面仍可使用，刷新后可能丢失。'
    }
  }

  return { favorites, compareItems, compareIds, compareNotice, favoriteNotice,
    toggleCompare, removeCompare, clearCompare, toggleFavorite }
}
