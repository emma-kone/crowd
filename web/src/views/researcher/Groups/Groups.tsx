import { BookmarkX, Search as SearchIcon } from 'lucide-react'
import { useState } from 'react'
import { Button } from '../../../components/Button'
import { CountNumber } from '../../../components/CountNumber'
import { IconButton } from '../../../components/IconButton'
import { useLanguage } from '../../../contexts/LanguageContext'
import type { Group } from '../../../hooks/useGroups'
import { simulateArrival } from '../../../services/api'
import type { Catalog, Criterion } from '../../../types/api'
import { describe } from '../../../utils/criteria'

interface Props {
  catalog: Catalog
  groups: Group[]
  onOpen: (criteria: Criterion[]) => void
  onUnfollow: (criteria: Criterion[]) => void
  /** Reloads the lists and asks every followed number again. */
  onNewData: () => Promise<void>
  onSearch: () => void
}

export function Groups({ catalog, groups, onOpen, onUnfollow, onNewData, onSearch }: Props) {
  const { t, format, language } = useLanguage()
  const [arrival, setArrival] = useState<number | 'failed' | null>(null)
  const [busy, setBusy] = useState(false)

  const simulate = async () => {
    setBusy(true)
    try {
      const { newcomers } = await simulateArrival()
      await onNewData()
      setArrival(newcomers)
    } catch {
      setArrival('failed')
    } finally {
      setBusy(false)
    }
  }

  const news = ({ change, since }: Group) =>
    change === null ? t.groups.since(new Date(since).toLocaleDateString(language, { day: 'numeric', month: 'long' }))
    : change === 0 ? t.groups.unchanged
    : change > 0 ? t.groups.more(format(change)) : t.groups.fewer(format(-change))

  const message = arrival === null ? t.groups.simulateHint : arrival === 'failed' ? t.offline : t.groups.arrived(format(arrival))

  return (
    <main className="max-w-[1100px] px-5 py-6 wide:px-10 wide:py-8">
      <h1>{t.groups.title}</h1>
      <p className="mt-2 mb-5 text-[17px] text-soft">{t.groups.intro}</p>

      {groups.length === 0 ? (
        <div className="rounded-xl border border-line bg-white p-8">
          <h2>{t.groups.empty}</h2>
          <p className="mt-1.5 mb-4 text-soft">{t.groups.emptyHint}</p>
          <Button look="dark" onClick={onSearch}>{t.groups.go}</Button>
        </div>
      ) : (
        <>
          <ul>
            {groups.map((group) => {
              const name = group.criteria.map((criterion) => describe(criterion, catalog, t, language)).join(', ')
              return (
                <li key={name} className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-6 gap-y-2 border-b border-line py-4 wide:grid-cols-[minmax(0,1fr)_auto_auto]">
                  <div>
                    <b className="text-lg font-semibold">{name}</b>
                    <p className={group.change ? 'font-semibold' : 'text-soft'}>{news(group)}</p>
                  </div>
                  <strong className="text-[34px] font-semibold tracking-tight">
                    {group.count === null ? t.result.refused : <CountNumber value={group.count} />}
                  </strong>
                  <div className="col-span-full -ml-2.5 flex gap-1 wide:col-span-1 wide:ml-0">
                    <IconButton icon={SearchIcon} label={t.groups.reopenLong} text={{ value: t.groups.reopen, show: 'mobile' }} onClick={() => onOpen(group.criteria)} />
                    <IconButton icon={BookmarkX} label={t.groups.unfollow} text={{ value: t.groups.unfollow, show: 'mobile' }} onClick={() => onUnfollow(group.criteria)} />
                  </div>
                </li>
              )
            })}
          </ul>
          <div className="mt-6">
            <Button look="dark" disabled={busy} onClick={simulate}>{t.groups.simulate}</Button>
            <p aria-live="polite" className="mt-2.5 text-[15px] text-soft">{message}</p>
          </div>
        </>
      )}
    </main>
  )
}
