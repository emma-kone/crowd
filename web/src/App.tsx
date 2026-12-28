import { useCallback, useEffect, useState } from 'react'
import { Button } from './components/Button'
import { Header } from './components/Header'
import { useLanguage } from './contexts/LanguageContext'
import { useGroups } from './hooks/useGroups'
import { useTab } from './hooks/useTab'
import { getCatalog, getExample } from './services/api'
import type { Catalog, Criterion } from './types/api'
import { toDraft, type Draft } from './utils/criteria'
import { Cleaning } from './views/backstage/Cleaning/Cleaning'
import { Security } from './views/backstage/Security/Security'
import { Groups } from './views/researcher/Groups/Groups'
import { Search } from './views/researcher/Search/Search'

export function App() {
  const { t } = useLanguage()
  const [tab, openTab] = useTab()
  const [catalog, setCatalog] = useState<Catalog | null>(null)
  const [drafts, setDrafts] = useState<Draft[]>([])
  const [dataVersion, setDataVersion] = useState(0)
  const [failed, setFailed] = useState(false)
  const { groups, isFollowed, follow, unfollow, refresh } = useGroups()

  const load = useCallback(async () => {
    setFailed(false)
    try {
      const [lists, example] = await Promise.all([getCatalog(), getExample()])
      setDrafts(example.criteria.map(toDraft))
      setCatalog(lists)
    } catch {
      setFailed(true)
    }
  }, [])
  useEffect(() => void load(), [load])

  const onNewData = async () => {
    setCatalog(await getCatalog())
    await refresh()
    setDataVersion((version) => version + 1)
  }
  const reopen = (criteria: Criterion[]) => {
    setDrafts(criteria.map(toDraft))
    openTab('search')
  }

  return (
    <div className="flex min-h-dvh flex-col">
      <Header tab={tab} groupCount={groups.length} />
      {!catalog ? (
        <main className="px-5 py-8 wide:px-10">
          <p className="mb-4">{failed ? t.offline : t.loading}</p>
          {failed && <Button look="dark" onClick={load}>{t.retry}</Button>}
        </main>
      ) : tab === 'groups' ? (
        <Groups catalog={catalog} groups={groups} onOpen={reopen} onUnfollow={unfollow} onNewData={onNewData} onSearch={() => openTab('search')} />
      ) : tab === 'cleaning' ? (
        <Cleaning />
      ) : tab === 'security' ? (
        <Security catalog={catalog} />
      ) : (
        <Search
          catalog={catalog} drafts={drafts} onDraftsChange={setDrafts} dataVersion={dataVersion}
          isFollowed={isFollowed} follow={follow} unfollow={unfollow}
        />
      )}
    </div>
  )
}
