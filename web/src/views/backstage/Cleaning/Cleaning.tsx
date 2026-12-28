import { useLanguage } from '../../../contexts/LanguageContext'
import { useLoaded } from '../../../hooks/useLoaded'
import { getReport } from '../../../services/api'
import type { RuleLine } from '../../../types/api'

export function Cleaning() {
  const { t, format } = useLanguage()
  const { data: report, failed } = useLoaded(getReport)
  if (!report) return <main className="px-5 py-8 wide:px-10">{failed ? t.offline : t.loading}</main>

  const sum = (key: 'kept' | 'removed' | 'rejected') => report.files.reduce((total, file) => total + file[key], 0)
  const rules = groupByRule(report.rules)
  const { checks } = report
  const shown = (count: number | null) => (count === null ? t.cleaning.underTen : format(count))

  return (
    <main className="flex-1">
      <div className="bg-deep px-5 py-6 text-on wide:px-10 wide:py-8">
        <h1>{t.cleaning.title}</h1>
        <p className="mt-2 text-on-soft">{t.cleaning.intro}</p>
        <dl className="mt-6 flex flex-wrap gap-1 text-deep">
          <Block count={format(sum('kept'))} name={t.cleaning.kept} className="bg-lit" />
          <Block count={format(sum('removed'))} name={t.cleaning.removed} className="bg-[#8fc7bd]" />
          <Block count={format(sum('rejected'))} name={t.cleaning.rejected} className="bg-[#f08a72]" />
        </dl>
        {sum('rejected') === 0 && <p className="mt-3 text-[15px] text-on-soft">{t.cleaning.noneRejected}</p>}
      </div>

      <div className="grid gap-x-16 gap-y-8 px-5 py-6 wide:grid-cols-2 wide:px-10 wide:py-8">
        <div>
          <h2>{t.cleaning.corrected}</h2>
          <Rules lines={rules.filter((line) => line.action !== 'noted')} />
        </div>
        <div>
          <h2>{t.cleaning.checks}</h2>
          <dl className="mb-8">
            <Check name={t.cleaning.leaks} value={format(checks.leaks)} />
            <Check name={t.cleaning.before} value={shown(checks.sql_before_shift)} />
            <Check name={t.cleaning.after} value={shown(checks.sql_after_shift)} />
            <Check name={t.cleaning.recount} value={shown(checks.python_recount)} />
          </dl>
          <h2>{t.cleaning.noted}</h2>
          <Rules lines={rules.filter((line) => line.action === 'noted')} />
        </div>
      </div>
    </main>
  )
}

/** One line per rule, adding up the files. */
function groupByRule(lines: RuleLine[]): RuleLine[] {
  const rules = new Map<string, RuleLine>()
  for (const line of lines) {
    const known = rules.get(line.rule)
    rules.set(line.rule, { ...line, rows: line.rows + (known?.rows ?? 0) })
  }
  return [...rules.values()]
}

function Rules({ lines }: { lines: RuleLine[] }) {
  const { t, format } = useLanguage()
  return (
    <ul>
      {lines.map(({ rule, rows, why, action }) => (
        <li key={rule} className="flex justify-between gap-4 border-b border-line py-3">
          <div>
            {t.rules[rule]?.name ?? rule}
            <p className="text-[15px] text-soft">{t.rules[rule]?.why ?? why}</p>
          </div>
          <p className="text-right whitespace-nowrap">
            <b>{format(rows)}</b>
            <span className="block text-sm text-soft">{t.actions[action]}</span>
          </p>
        </li>
      ))}
    </ul>
  )
}

function Block({ count, name, className }: { count: string; name: string; className: string }) {
  return (
    <div className={`flex min-w-[130px] flex-1 basis-[190px] flex-col-reverse px-4 py-3 ${className}`}>
      <dt>{name}</dt>
      <dd className="text-[28px] leading-tight font-semibold">{count}</dd>
    </div>
  )
}

function Check({ name, value }: { name: string; value: string }) {
  return (
    <div className="flex justify-between gap-4 border-b border-line py-3">
      <dt>{name}</dt>
      <dd className="font-semibold">{value}</dd>
    </div>
  )
}
