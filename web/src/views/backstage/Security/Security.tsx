import { motion } from 'motion/react'
import { useEffect, useRef, useState } from 'react'
import { useLanguage } from '../../../contexts/LanguageContext'
import { runAttack } from '../../../services/api'
import type { Catalog, Outcome } from '../../../types/api'
import { describe } from '../../../utils/criteria'

const ATTACKS = ['one_person', 'subtraction', 'hidden_name', 'impossible_date', 'unknown_patient', 'other_unit', 'wrong_unit', 'not_a_number'] as const
type Attack = (typeof ATTACKS)[number]

export function Security({ catalog }: { catalog: Catalog }) {
  const { t, language } = useLanguage()
  const [chosen, setChosen] = useState<Attack>('one_person')
  const [outcome, setOutcome] = useState<Outcome | null>(null)
  const panel = useRef<HTMLDivElement>(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    let current = true
    setFailed(false)
    runAttack(chosen).then(
      (result) => current && setOutcome(result),
      () => current && setFailed(true),
    )
    return () => {
      current = false
    }
  }, [chosen])

  const ready = outcome?.id === chosen ? outcome : null
  return (
    <main className="grid flex-1 wide:grid-cols-[minmax(0,540px)_minmax(0,1fr)]">
      <div className="px-5 py-6 wide:px-10 wide:py-8">
        <h1>{t.security.title}</h1>
        <p className="mt-2 text-soft">{t.security.intro}</p>
        <div className="mt-5 grid gap-2">
          {ATTACKS.map((attack) => (
            <button
              key={attack}
              type="button"
              aria-pressed={attack === chosen}
              onClick={() => {
                setChosen(attack)
                if (matchMedia('(width < 62.5rem)').matches) panel.current?.scrollIntoView({ behavior: 'smooth' })
              }}
              className="group rounded-[10px] border border-line bg-white px-4 py-2.5 text-left transition-colors hover:border-ink aria-pressed:border-ink aria-pressed:bg-ink aria-pressed:text-white"
            >
              <b className="block text-lg font-semibold">{t.security.attacks[attack].name}</b>
              <span className="text-[15px] text-soft group-aria-pressed:text-on-soft">{t.security.attacks[attack].what}</span>
            </button>
          ))}
        </div>
      </div>

      <div ref={panel} aria-live="polite" className="min-h-dvh bg-deep wide:min-h-0 px-5 py-6 text-on wide:px-10 wide:py-8">
        {!ready ? (
          <p className="text-on-soft">{failed ? t.offline : t.security.running}</p>
        ) : (
          <motion.div key={chosen} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25 }}>
            <h2>{t.security.sent}</h2>
            <div className="mt-2 mb-10 rounded-[10px] border border-deep-line px-5 py-4 text-lg break-words">
              {ready.criteria.length > 0 ? (
                ready.criteria.map((criterion) => describe(criterion, catalog, t, language)).join(', ')
              ) : (
                <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-5 gap-y-1">
                  {Object.entries(ready.sent).map(([column, value]) => (
                    <div key={column} className="contents">
                      <dt className="text-on-soft">{column}</dt>
                      <dd>{value}</dd>
                    </div>
                  ))}
                </dl>
              )}
            </div>
            <h2>{t.security.answer}</h2>
            <p className={`text-[72px] leading-[1.05] font-semibold tracking-tight wide:text-[92px] ${ready.verdict === 'changed' ? 'text-good' : 'text-stop'}`}>
              {t.security.verdict[ready.verdict]}
            </p>
            <div className="mt-3.5 grid max-w-[620px] gap-3 text-xl">
              {ready.stored && <p className="font-semibold">{t.security.stored(ready.stored)}</p>}
              <p>{t.security.attacks[chosen].why}</p>
              {ready.answer_before !== null && ready.answer_after !== null && (
                <p className="text-base text-on-soft">
                  {ready.answer_before === ready.answer_after
                    ? t.security.answerKept(ready.answer_after)
                    : t.security.answerMoved(ready.answer_before, ready.answer_after)}
                </p>
              )}
            </div>
          </motion.div>
        )}
      </div>
    </main>
  )
}
