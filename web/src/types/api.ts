export type Mode = 'any' | 'all'

export type Criterion =
  | { type: 'diagnosis'; codes: string[]; mode: Mode }
  | { type: 'drug'; names: string[]; mode: Mode }
  | { type: 'lab'; code: string; op: '>' | '>=' | '<' | '<='; value: number; when: 'any' | 'after_drug' }
  | { type: 'age'; op: '>=' | '<'; value: number; when: 'latest' | 'drug_start' }
  | { type: 'sex'; value: 'female' | 'male' }

export type CriterionType = Criterion['type']

export interface Item {
  code: string
  en: string
  fr: string
  synonyms: string[]
  /** null means fewer than 10, zero included */
  patients: number | null
  unit: string | null
  typical: number | null
}

export interface Catalog {
  total: number
  diagnosis: Item[]
  drug: Item[]
  lab: Item[]
}

export type RefusalReason = 'small_group' | 'almost_everyone' | 'rare_choice'

export interface Answer {
  status: 'ok' | 'refused'
  count: number | null
  reason: RefusalReason | null
  total: number
  steps: { count: number | null }[]
}

export interface Phrase {
  criteria: Criterion[]
  not_understood: string[]
  too_rare: string[]
  threshold_guessed: boolean
}

export interface RuleLine {
  file: string
  rule: string
  action: 'rejected' | 'removed' | 'changed' | 'noted'
  rows: number
  why: string
}

export interface Report {
  checks: { sql_before_shift: number | null; sql_after_shift: number | null; python_recount: number | null; leaks: number }
  files: { file: string; received: number; kept: number; rejected: number; removed: number }[]
  rules: RuleLine[]
}

export interface Outcome {
  id: string
  sent: Record<string, string>
  criteria: Criterion[]
  verdict: 'rejected' | 'changed' | 'refused' | 'ok'
  rule: string
  stored: string | null
  answer_before: number | null
  answer_after: number | null
}
