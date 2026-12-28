import { useEffect, useState } from 'react'

export const TABS = ['search', 'groups', 'cleaning', 'security'] as const
export type Tab = (typeof TABS)[number]

const fromAddress = (): Tab => TABS.find((tab) => tab === location.hash.slice(1)) ?? 'search'

/** The current screen, kept in the address so that the back button and links work. */
export function useTab() {
  const [tab, setTab] = useState(fromAddress)

  useEffect(() => {
    const follow = () => {
      setTab(fromAddress())
      scrollTo(0, 0)
    }
    addEventListener('hashchange', follow)
    return () => removeEventListener('hashchange', follow)
  }, [])

  return [tab, (next: Tab) => (location.hash = next)] as const
}
