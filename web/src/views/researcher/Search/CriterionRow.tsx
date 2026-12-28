import { X } from 'lucide-react'
import { useState, type ReactNode } from 'react'
import { IconButton } from '../../../components/IconButton'
import { Picker, type Option } from '../../../components/Picker'
import { useLanguage } from '../../../contexts/LanguageContext'
import type { Catalog, Criterion, Item } from '../../../types/api'
import type { Draft } from '../../../utils/criteria'
import { readableUnit, readNumber } from '../../../utils/text'

interface Props {
  draft: Draft
  catalog: Catalog
  withDrug: boolean
  /** Opens the first menu right away, for a criterion that was just added empty. */
  startOpen: boolean
  onChange: (criterion: Criterion) => void
  onRemove: () => void
}

export function CriterionRow({ draft, onRemove, ...editor }: Props) {
  const { t } = useLanguage()
  return (
    <li className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-3 border-b border-line py-2 wide:grid-cols-[96px_minmax(0,1fr)_auto]">
      <span className="text-soft">{t.criterion[draft.type]}</span>
      <div className="col-span-full row-start-2 flex flex-wrap items-center gap-1.5 wide:col-span-1 wide:col-start-2 wide:row-start-1">
        <Editor draft={draft} {...editor} />
      </div>
      <IconButton icon={X} label={t.search.remove} onClick={onRemove} />
    </li>
  )
}

function Editor({ draft, catalog, withDrug, startOpen, onChange }: Omit<Props, 'onRemove'>): ReactNode {
  const { t, format, language } = useLanguage()

  const toOptions = (items: Item[]): Option[] =>
    items.map((item) => ({
      value: item.code,
      label: item[language],
      keywords: [item.en, item.fr, ...item.synonyms],
      detail: item.patients === null ? t.picker.few : format(item.patients),
      disabled: item.patients === null,
    }))
  /** Small menu made of fixed choices. */
  const menu = <Value extends string>(name: string, texts: Record<Value, string>, value: Value, change: (value: Value) => void) => (
    <Picker
      name={name}
      options={(Object.entries(texts) as [Value, string][]).map(([key, label]) => ({ value: key, label }))}
      selected={[value]}
      onChange={([next]) => change(next as Value)}
    />
  )

  switch (draft.type) {
    case 'diagnosis':
      return (
        <Picker
          name={t.criterion.diagnosis} placeholder={t.choose.diagnosis} searchable startOpen={startOpen}
          options={toOptions(catalog.diagnosis)} selected={draft.codes}
          onChange={(codes) => onChange({ ...draft, codes })}
          multiple={{ mode: draft.mode, onModeChange: (mode) => onChange({ ...draft, mode }) }}
        />
      )
    case 'drug':
      return (
        <Picker
          name={t.criterion.drug} placeholder={t.choose.drug} searchable startOpen={startOpen}
          options={toOptions(catalog.drug)} selected={draft.names}
          onChange={(names) => onChange({ ...draft, names })}
          multiple={{ mode: draft.mode, onModeChange: (mode) => onChange({ ...draft, mode }) }}
        />
      )
    case 'lab': {
      const lab = catalog.lab.find((item) => item.code === draft.code)
      return (
        <>
          <Picker
            name={t.criterion.lab} placeholder={t.choose.lab} searchable startOpen={startOpen}
            options={toOptions(catalog.lab)} selected={draft.code ? [draft.code] : []}
            onChange={([code = '']) => onChange({ ...draft, code, value: catalog.lab.find((item) => item.code === code)?.typical ?? 0 })}
          />
          {lab && (
            <>
              {menu(t.comparison, t.op, draft.op, (op) => onChange({ ...draft, op }))}
              <NumberField key={draft.code} label={t.threshold} value={draft.value} onChange={(value) => onChange({ ...draft, value })} />
              <span>{readableUnit(lab.unit)}</span>
              {withDrug && menu(t.moment, t.labWhen, draft.when, (when) => onChange({ ...draft, when }))}
            </>
          )}
        </>
      )
    }
    case 'age':
      return (
        <>
          {menu(t.comparison, t.ageOp, draft.op, (op) => onChange({ ...draft, op }))}
          <NumberField label={t.ageInYears} value={draft.value} max={90} onChange={(value) => onChange({ ...draft, value: Math.round(value) })} />
          <span>{t.years}</span>
          {withDrug && menu(t.moment, t.ageWhen, draft.when, (when) => onChange({ ...draft, when }))}
        </>
      )
    case 'sex':
      return menu(t.criterion.sex, t.sex, draft.value, (value) => onChange({ ...draft, value }))
  }
}

interface NumberFieldProps {
  label: string
  value: number
  max?: number
  onChange: (value: number) => void
}

/** Accepts a comma or a dot, and lets the field be empty while typing. */
function NumberField({ label, value, max = 1e6, onChange }: NumberFieldProps) {
  const { language } = useLanguage()
  const [text, setText] = useState(() => value.toLocaleString(language, { useGrouping: false }))
  const number = readNumber(text)
  const valid = number !== null && number >= (max === 90 ? 0 : -max) && number <= max
  return (
    <input
      aria-label={label}
      aria-invalid={!valid}
      inputMode="decimal"
      value={text}
      onChange={(event) => {
        setText(event.target.value)
        const next = readNumber(event.target.value)
        if (next !== null && next >= (max === 90 ? 0 : -max) && next <= max) onChange(next)
      }}
      className="h-11 w-20 rounded-lg border border-line bg-white px-2.5 font-semibold hover:border-ink aria-invalid:border-stop"
    />
  )
}
