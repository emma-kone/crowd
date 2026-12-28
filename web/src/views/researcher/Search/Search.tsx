import { Plus, RotateCcw } from 'lucide-react'
import { useInView } from 'motion/react'
import { useRef, useState } from 'react'
import { Button } from '../../../components/Button'
import { IconButton } from '../../../components/IconButton'
import { useLanguage } from '../../../contexts/LanguageContext'
import { useCount } from '../../../hooks/useCount'
import type { Catalog, Criterion, CriterionType } from '../../../types/api'
import { hasDrug, newDraft, toDraft, toQuestion, type Draft } from '../../../utils/criteria'
import { CriterionRow } from './CriterionRow'
import { PhraseForm } from './PhraseForm'
import { ResultPanel } from './ResultPanel'

interface Props {
  catalog: Catalog
  drafts: Draft[]
  onDraftsChange: (drafts: Draft[]) => void
  dataVersion: number
  isFollowed: (criteria: Criterion[]) => boolean
  follow: (criteria: Criterion[], count: number) => void
  unfollow: (criteria: Criterion[]) => void
}

const TYPES: CriterionType[] = ['diagnosis', 'drug', 'lab', 'age', 'sex']

export function Search({ catalog, drafts, onDraftsChange, dataVersion, isFollowed, follow, unfollow }: Props) {
  const { t, format } = useLanguage()
  const { counted, failed } = useCount(toQuestion(drafts), dataVersion)
  const [opened, setOpened] = useState({ id: '', times: 0 })
  const panel = useRef<HTMLDivElement>(null)
  const resultVisible = useInView(panel, { margin: '0px 0px -200px 0px' })
  const followed = counted !== null && isFollowed(counted.criteria)

  /** Diagnoses and drugs accept several choices: reopen the menu already there instead of adding a line. */
  const add = (type: CriterionType) => {
    const existing = ['diagnosis', 'drug'].includes(type) && drafts.findLast((draft) => draft.type === type)
    const draft = existing || newDraft(type, hasDrug(drafts))
    setOpened({ id: draft.id, times: opened.times + 1 })
    if (!existing) onDraftsChange([...drafts, draft])
  }
  const toggleFollow = () => {
    if (counted?.answer.count == null) return
    if (followed) unfollow(counted.criteria)
    else follow(counted.criteria, counted.answer.count)
  }

  return (
    <main className="grid flex-1 grid-cols-[minmax(0,1fr)] wide:grid-cols-[minmax(0,540px)_minmax(0,1fr)]">
      <div className="px-5 py-6 wide:px-10 wide:py-8">
        <h1>{t.search.title}</h1>
        <PhraseForm catalog={catalog} onUnderstood={(criteria) => onDraftsChange(criteria.map(toDraft))} onSuggestion={(criterion) => onDraftsChange([...drafts, toDraft(criterion)])} />

        <div className="mt-5 flex items-center justify-between">
          <h2>{t.search.criteria}</h2>
          {drafts.length > 0 && (
            <IconButton icon={RotateCcw} label={t.search.reset} text={{ value: t.search.reset, show: 'always' }} onClick={() => onDraftsChange([])} />
          )}
        </div>
        {drafts.length ? (
          <ul>
            {drafts.map((draft) => (
              <CriterionRow
                key={draft.id === opened.id ? `${draft.id}-${opened.times}` : draft.id}
                draft={draft}
                catalog={catalog}
                withDrug={hasDrug(drafts)}
                startOpen={draft.id === opened.id && ['diagnosis', 'drug', 'lab'].includes(draft.type)}
                onChange={(criterion) => onDraftsChange(drafts.map((d) => (d.id === draft.id ? { ...criterion, id: d.id } : d)))}
                onRemove={() => onDraftsChange(drafts.filter((d) => d.id !== draft.id))}
              />
            ))}
          </ul>
        ) : (
          <p className="border-b border-line py-3.5 text-soft">{t.search.empty}</p>
        )}
        <div className="mt-3 flex flex-wrap gap-2">
          {TYPES.map((type) => (
            <Button key={type} look="outline" icon={Plus} aria-label={t.search.add(t.criterion[type])} onClick={() => add(type)} className="px-3!">
              {t.criterion[type]}
            </Button>
          ))}
        </div>
      </div>

      <ResultPanel ref={panel} counted={counted} failed={failed} catalog={catalog} followed={followed} onFollow={toggleFollow} />

      {counted && !resultVisible && (
        <button type="button" onClick={() => panel.current?.scrollIntoView({ behavior: 'smooth' })} className="fixed inset-x-0 bottom-0 z-20 flex items-center justify-between bg-lit px-5 py-3 text-ink wide:hidden">
          <b className="text-2xl">{counted.answer.count === null ? t.result.refused : t.result.patients(format(counted.answer.count))}</b>
          <span>{t.result.detail}</span>
        </button>
      )}
    </main>
  )
}
