import type { Language, Texts } from '../constants/texts'
import type { Catalog, Criterion, CriterionType, Item } from '../types/api'
import { readableUnit } from './text'

/** A criterion on screen. The id keeps React rows stable while they are edited. */
export type Draft = Criterion & { id: string }

export const toDraft = (criterion: Criterion): Draft => ({ ...criterion, id: crypto.randomUUID() })

export const hasDrug = (criteria: Criterion[]) => criteria.some((c) => c.type === 'drug' && c.names.length > 0)

export function newDraft(type: CriterionType, withDrug: boolean): Draft {
  const blank: Record<CriterionType, Criterion> = {
    diagnosis: { type: 'diagnosis', codes: [], mode: 'any' },
    drug: { type: 'drug', names: [], mode: 'any' },
    lab: { type: 'lab', code: '', op: '>', value: 0, when: 'any' },
    age: { type: 'age', op: '>=', value: 18, when: withDrug ? 'drug_start' : 'latest' },
    sex: { type: 'sex', value: 'female' },
  }
  return toDraft(blank[type])
}

const isComplete = (c: Criterion) =>
  c.type === 'diagnosis' ? c.codes.length > 0 : c.type === 'drug' ? c.names.length > 0 : c.type !== 'lab' || c.code !== ''

/** What is really asked: complete criteria only, and nothing "after the drug" once the drug is gone. */
export function toQuestion(drafts: Draft[]): Criterion[] {
  const withDrug = hasDrug(drafts)
  return drafts.filter(isComplete).map(({ id: _, ...criterion }) => {
    if (withDrug) return criterion
    if (criterion.type === 'lab') return { ...criterion, when: 'any' }
    if (criterion.type === 'age') return { ...criterion, when: 'latest' }
    return criterion
  })
}

export const labelOf = (items: Item[], code: string, language: Language) =>
  items.find((item) => item.code === code)?.[language] ?? code

export function describe(criterion: Criterion, catalog: Catalog, t: Texts, language: Language): string {
  const join = (items: Item[], codes: string[], mode: 'any' | 'all') =>
    codes.map((code) => labelOf(items, code, language)).join(mode === 'any' ? t.describe.or : t.describe.and)
  switch (criterion.type) {
    case 'diagnosis':
      return join(catalog.diagnosis, criterion.codes, criterion.mode)
    case 'drug':
      return join(catalog.drug, criterion.names, criterion.mode)
    case 'lab': {
      const unit = readableUnit(catalog.lab.find((item) => item.code === criterion.code)?.unit ?? null)
      const threshold = `${criterion.value.toLocaleString(language)}${unit && (unit === '%' && language === 'en' ? '%' : ` ${unit}`)}`
      const after = criterion.when === 'after_drug' ? t.describe.afterStart : ''
      return `${labelOf(catalog.lab, criterion.code, language)} ${t.op[criterion.op]} ${threshold}${after}`
    }
    case 'age':
      return (
        (criterion.op === '>=' ? t.describe.atLeastAge : t.describe.underAge)(criterion.value) +
        (criterion.when === 'drug_start' ? t.describe.atStart : '')
      )
    case 'sex':
      return t.sex[criterion.value]
  }
}
