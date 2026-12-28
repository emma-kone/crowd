import { useCallback, useEffect, useState } from 'react'
import { countPatients } from '../services/api'
import type { Criterion } from '../types/api'

const STORAGE_KEY = 'crowd-groups'
const SMALL_GROUP = 10

export interface Group {
  criteria: Criterion[]
  /** Last published number. Null once the group fell under 10. */
  count: number | null
  since: string
  /** Difference with the previous published number, null before the first update, 0 when hidden. */
  change: number | null
}

const keyOf = (criteria: Criterion[]) => JSON.stringify(criteria.map((c) => JSON.stringify(c)).sort())

function readSaved(): Group[] {
  try {
    return JSON.parse(localStorage.getItem(STORAGE_KEY) ?? '[]') as Group[]
  } catch {
    return []
  }
}

/** The groups the researcher chose to follow, kept in this browser. */
export function useGroups() {
  const [groups, setGroups] = useState(readSaved)

  useEffect(() => localStorage.setItem(STORAGE_KEY, JSON.stringify(groups)), [groups])

  const isFollowed = (criteria: Criterion[]) => groups.some((group) => keyOf(group.criteria) === keyOf(criteria))
  const follow = (criteria: Criterion[], count: number) =>
    setGroups((current) => [...current, { criteria, count, since: new Date().toISOString(), change: null }])
  const unfollow = (criteria: Criterion[]) =>
    setGroups((current) => current.filter((group) => keyOf(group.criteria) !== keyOf(criteria)))

  /** Asks every number again. A change under 10 is never shown, only that it is hidden. */
  const refresh = useCallback(async (current: Group[]) => {
    const updated = await Promise.all(
      current.map(async (group): Promise<Group> => {
        const { count } = await countPatients(group.criteria)
        if (count === null || group.count === null) return { ...group, count, change: null }
        const change = count - group.count
        return Math.abs(change) < SMALL_GROUP ? { ...group, change: 0 } : { ...group, count, change }
      }),
    )
    setGroups(updated)
  }, [])

  return { groups, isFollowed, follow, unfollow, refresh: () => refresh(groups) }
}
