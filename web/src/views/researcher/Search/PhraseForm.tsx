import { Plus, Search as SearchIcon } from 'lucide-react'
import { useRef, useState, type FormEvent } from 'react'
import { Button } from '../../../components/Button'
import { useLanguage } from '../../../contexts/LanguageContext'
import { getAssistant, readPhrase, suggestCriteria } from '../../../services/api'
import type { Catalog, Criterion, Phrase } from '../../../types/api'
import { describe, labelOf } from '../../../utils/criteria'

interface Props {
  catalog: Catalog
  onUnderstood: (criteria: Criterion[]) => void
  onSuggestion: (criterion: Criterion) => void
}

export function PhraseForm({ catalog, onUnderstood, onSuggestion }: Props) {
  const { t, language } = useLanguage()
  const [text, setText] = useState('')
  const [phrase, setPhrase] = useState<Phrase | null>(null)
  const [failed, setFailed] = useState(false)
  /** Null while the local AI is thinking. */
  const [suggestions, setSuggestions] = useState<Criterion[] | null>([])
  const [accepted, setAccepted] = useState<Criterion[]>([])
  const lastSearch = useRef(0)

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    if (!text.trim()) return
    try {
      const read = await readPhrase(text)
      setPhrase(read)
      setAccepted([])
      setFailed(false)
      if (read.criteria.length) onUnderstood(read.criteria)
      void askAssistant(read.not_understood)
    } catch {
      setFailed(true)
    }
  }

  /** Optional: without a local AI, the search simply shows the words it did not understand. */
  const askAssistant = async (words: string[]) => {
    const search = ++lastSearch.current
    const show = (found: Criterion[] | null) => search === lastSearch.current && setSuggestions(found)
    show([])
    try {
      if (!words.length || !(await getAssistant()).available) return
      show(null)
      show(await suggestCriteria(text))
    } catch {
      show([])
    }
  }

  const nameOf = (code: string) => labelOf([...catalog.diagnosis, ...catalog.drug, ...catalog.lab], code, language)
  /** A family can hold twelve drugs: the menu lists them all once it is chosen. */
  const shortName = (criterion: Criterion) =>
    criterion.type === 'drug' && criterion.names.length > 4
      ? describe({ ...criterion, names: criterion.names.slice(0, 3) }, catalog, t, language).replaceAll(t.describe.or, ', ') + t.assistant.others(criterion.names.length - 3)
      : describe(criterion, catalog, t, language)
  const warnings = phrase
    ? [
        phrase.not_understood.length > 0 && !accepted.length && t.search.ignored(phrase.not_understood.map((words) => `“${words}”`).join(', ')),
        phrase.too_rare.length > 0 && t.search.tooRare(phrase.too_rare.map(nameOf).join(', ')),
        phrase.threshold_guessed && t.search.guessed,
      ].filter((warning) => warning !== false)
    : []

  return (
    <>
      <form onSubmit={submit} className="mt-5 flex rounded-xl border-2 border-ink bg-white p-1 focus-within:ring-3 focus-within:ring-lit">
        <input
          aria-label={t.search.label}
          placeholder={t.search.placeholder}
          autoComplete="off"
          maxLength={500}
          value={text}
          onChange={(event) => setText(event.target.value)}
          className="min-w-0 flex-1 px-3 py-2.5 text-[17px] outline-none placeholder:text-soft"
        />
        <Button look="dark" icon={SearchIcon} type="submit">{t.search.submit}</Button>
      </form>
      <div aria-live="polite" className="mt-2 text-[15px]">
        <p className="text-soft">
          {failed ? t.offline : !phrase ? t.search.hint : phrase.criteria.length ? t.search.understood : t.search.nothing}
        </p>
        {!failed && warnings.map((warning) => (
          <p key={warning} className="mt-2 rounded-lg border border-stop bg-[#fff4f1] px-3 py-2">{warning}</p>
        ))}
        {!failed && accepted.length > 0 && (
          <p className="mt-2 rounded-lg border border-line bg-white px-3 py-2">
            {t.assistant.accepted(accepted.map(shortName).join(', '), phrase!.not_understood.map((words) => `“${words}”`).join(', '))}
          </p>
        )}
        {suggestions === null && <p className="mt-2 text-soft">{t.assistant.thinking}</p>}
        {!!suggestions?.length && (
          <div className="mt-2 flex flex-wrap items-center gap-2">
            {t.assistant.suggests}
            {suggestions.map((suggestion) => (
              <Button
                key={JSON.stringify(suggestion)} look="outline" icon={Plus}
                onClick={() => {
                  onSuggestion(suggestion)
                  setAccepted([...accepted, suggestion])
                  setSuggestions(suggestions.filter((other) => other !== suggestion))
                }}
              >
                {shortName(suggestion)}
              </Button>
            ))}
          </div>
        )}
      </div>
    </>
  )
}
