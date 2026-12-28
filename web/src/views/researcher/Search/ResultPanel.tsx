import { Bookmark, BookmarkCheck } from 'lucide-react'
import { motion } from 'motion/react'
import type { Ref } from 'react'
import { Button } from '../../../components/Button'
import { CountNumber } from '../../../components/CountNumber'
import { useLanguage } from '../../../contexts/LanguageContext'
import type { Counted } from '../../../hooks/useCount'
import type { Catalog } from '../../../types/api'
import { describe } from '../../../utils/criteria'
import { DotField } from './DotField'

interface Props {
  ref: Ref<HTMLDivElement>
  counted: Counted | null
  failed: boolean
  catalog: Catalog
  followed: boolean
  onFollow: () => void
}

export function ResultPanel({ ref, counted, failed, catalog, followed, onFollow }: Props) {
  const { t, format, language } = useLanguage()
  if (!counted) return <div ref={ref} className="bg-deep text-on" />

  const { criteria, answer } = counted
  const refused = answer.count === null
  const steps = [
    { name: t.result.all, count: answer.total as number | null },
    ...answer.steps.map((step, index) => ({ name: describe(criteria[index]!, catalog, t, language), count: step.count })),
  ]
  return (
    <div ref={ref} className="bg-deep px-5 pt-6 pb-24 text-on wide:px-10 wide:py-8">
      <DotField total={answer.total} lit={answer.count} />

      <div aria-live="polite" aria-atomic className="mt-5 mb-6 flex flex-wrap items-end gap-x-6 gap-y-3">
        <p className={`font-semibold tracking-tight ${refused ? 'text-[72px] leading-none text-stop wide:text-[92px]' : 'text-[104px] leading-[.85] text-lit wide:text-[136px]'}`}>
          {refused ? t.result.refused : <CountNumber value={answer.count!} />}
        </p>
        <p className="max-w-[400px] text-[17px]">
          {failed ? t.result.failed
            : answer.reason ? t.result.reasons[answer.reason]
            : criteria.length ? t.result.matching(format(answer.total)) : t.result.everyone}
        </p>
      </div>

      {!refused && criteria.length > 0 && (
        <Button look="lit" icon={followed ? BookmarkCheck : Bookmark} aria-pressed={followed} onClick={onFollow}>
          {followed ? t.result.followed : t.result.follow}
        </Button>
      )}

      {criteria.length > 0 && (
        <>
          <h2 className="mt-6 mb-2">{t.result.effect}</h2>
          <ol>
            {steps.map(({ name, count }, index) => (
              <li key={`${index}-${name}`} className="grid grid-cols-[minmax(0,1fr)_70px] items-center gap-x-3.5 gap-y-1 py-1.5 wide:grid-cols-[270px_1fr_70px]">
                <span>{name}</span>
                <span aria-hidden className="order-3 col-span-full block h-[9px] wide:order-none wide:col-span-1">
                  <motion.i
                    className={`block h-full rounded-xs ${index === steps.length - 1 ? 'bg-lit' : 'bg-bar'}`}
                    initial={false}
                    animate={{ width: `${((count ?? 0) / answer.total) * 100}%` }}
                    transition={{ duration: 0.45, ease: [0.2, 0.8, 0.2, 1] }}
                  />
                </span>
                <b className={`text-right ${count === null ? 'font-normal text-on-soft' : ''}`}>{count === null ? t.result.hidden : format(count)}</b>
              </li>
            ))}
          </ol>
          {steps.some(({ count }) => count === null) && <p className="mt-2 text-[15px] text-on-soft">{t.result.hiddenNote}</p>}
        </>
      )}
    </div>
  )
}
