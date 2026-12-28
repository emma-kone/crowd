import { Check, ChevronDown, RotateCcw } from 'lucide-react'
import { useEffect, useId, useLayoutEffect, useMemo, useRef, useState, type KeyboardEvent } from 'react'
import { useLanguage } from '../contexts/LanguageContext'
import type { Mode } from '../types/api'
import { plain } from '../utils/text'
import { Button } from './Button'
import { IconButton } from './IconButton'

export interface Option {
  value: string
  label: string
  /** Other words that find this option. */
  keywords?: string[]
  /** Small text on the right: number of patients or unit. */
  detail?: string
  disabled?: boolean
}

interface Props {
  name: string
  options: Option[]
  selected: string[]
  onChange: (selected: string[]) => void
  placeholder?: string
  searchable?: boolean
  /** Several choices at once, combined with "at least one" or "all of them". */
  multiple?: { mode: Mode; onModeChange: (mode: Mode) => void }
  startOpen?: boolean
}

const MAX_HEIGHT = 300

export function Picker(props: Props) {
  const { name, options, selected, placeholder, multiple, startOpen = false } = props
  const [open, setOpen] = useState(startOpen)
  const box = useRef<HTMLSpanElement>(null)
  const button = useRef<HTMLButtonElement>(null)

  useEffect(() => {
    if (!open) return
    const closeOutside = (event: PointerEvent) => {
      if (!box.current?.contains(event.target as Node)) setOpen(false)
    }
    document.addEventListener('pointerdown', closeOutside)
    return () => document.removeEventListener('pointerdown', closeOutside)
  }, [open])

  const labels = selected.map((value) => options.find((option) => option.value === value)?.label ?? value)
  const summary = labels.slice(0, 2).join(', ') + (labels.length > 2 ? ` + ${labels.length - 2}` : '')

  return (
    <span ref={box} className={`relative inline-block max-w-full ${multiple || placeholder ? 'w-full' : ''}`}>
      <button
        ref={button}
        type="button"
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-label={`${name}: ${summary || placeholder}`}
        onClick={() => setOpen(!open)}
        onKeyDown={(event) => {
          if (!open && ['ArrowDown', 'ArrowUp'].includes(event.key)) {
            event.preventDefault()
            setOpen(true)
          }
        }}
        className={`flex min-h-11 w-full items-center justify-between gap-2.5 rounded-lg border bg-white px-3 py-2 text-left hover:border-ink aria-expanded:border-ink ${summary ? 'border-line font-semibold' : 'border-line text-soft'}`}
      >
        <span>{summary || placeholder}</span>
        <ChevronDown aria-hidden size={18} className="flex-none text-ink" />
      </button>
      {open && (
        <List
          {...props}
          onClose={() => {
            setOpen(false)
            button.current?.focus()
          }}
        />
      )}
    </span>
  )
}

function List({ name, options, selected, onChange, searchable, multiple, onClose }: Props & { onClose: () => void }) {
  const { t, language } = useLanguage()
  const id = useId()
  const panel = useRef<HTMLDivElement>(null)
  const list = useRef<HTMLUListElement>(null)
  const search = useRef<HTMLInputElement>(null)
  const [query, setQuery] = useState('')
  const [place, setPlace] = useState({ above: false, left: 0, height: MAX_HEIGHT })

  // Sorted once on opening, so that rows do not jump while several are being checked.
  const [sorted] = useState(() => {
    if (!searchable) return options
    const rank = (option: Option) => (selected.includes(option.value) ? 0 : option.disabled ? 2 : 1)
    return [...options].sort((a, b) => rank(a) - rank(b) || a.label.localeCompare(b.label, language))
  })
  const [active, setActive] = useState(() => (multiple ? 0 : Math.max(0, sorted.findIndex((o) => o.value === selected[0]))))

  const visible = useMemo(() => {
    const typed = plain(query.trim())
    if (!typed) return sorted
    const score = (option: Option) => {
      const label = plain(option.label)
      if (label.startsWith(typed)) return 0
      if (label.includes(typed)) return 1
      return option.keywords?.some((word) => plain(word).split(' ').some((part) => part.startsWith(typed)) || plain(word).startsWith(typed)) ? 2 : 3
    }
    return sorted
      .map((option) => ({ option, score: score(option) }))
      .filter((found) => found.score < 3)
      .sort((a, b) => Number(a.option.disabled ?? false) - Number(b.option.disabled ?? false) || a.score - b.score)
      .map((found) => found.option)
  }, [query, sorted])

  // Opens upwards when there is no room below, and never leaves the screen on the right.
  useLayoutEffect(() => {
    const anchor = panel.current?.parentElement
    if (!anchor || !panel.current) return
    anchor.scrollIntoView({ block: 'nearest' })
    const around = anchor.getBoundingClientRect()
    const below = innerHeight - around.bottom - (innerWidth < 1000 ? 76 : 16)
    const above = below < 300 && around.top > below
    const room = (above ? around.top - 16 : below) - (searchable ? 92 : 12) - (multiple ? 64 : 0)
    const overflow = innerWidth - 12 - panel.current.offsetWidth - around.left
    setPlace({ above, left: Math.min(0, overflow), height: Math.max(150, Math.min(MAX_HEIGHT, room)) })
    ;(search.current ?? list.current)?.focus({ preventScroll: true })
  }, [searchable, multiple === undefined])

  useEffect(() => {
    list.current?.querySelector('[data-active]')?.scrollIntoView({ block: 'nearest' })
  }, [active])

  const choose = (option: Option | undefined) => {
    if (!option || option.disabled) return
    if (!multiple) {
      onChange([option.value])
      return onClose()
    }
    onChange(selected.includes(option.value) ? selected.filter((value) => value !== option.value) : [...selected, option.value])
  }

  const onKeyDown = (event: KeyboardEvent) => {
    const inList = event.target === search.current || event.target === list.current
    if (event.key === 'Escape' || (event.key === 'Tab' && !multiple)) {
      event.preventDefault()
      onClose()
    } else if (inList && ['ArrowDown', 'ArrowUp'].includes(event.key) && visible.length) {
      event.preventDefault()
      setActive((active + (event.key === 'ArrowDown' ? 1 : -1) + visible.length) % visible.length)
    } else if (inList && (event.key === 'Enter' || (event.key === ' ' && !searchable))) {
      event.preventDefault()
      choose(visible[active])
    }
  }

  const activeId = visible.length ? `${id}-${active}` : undefined
  return (
    <div
      ref={panel}
      onKeyDown={onKeyDown}
      style={{ left: place.left }}
      className={`absolute z-30 w-max max-w-[calc(100vw-24px)] min-w-full rounded-xl border border-ink bg-white p-2 shadow-[0_14px_34px_rgb(11_42_46/.2)] ${searchable ? 'sm:min-w-[min(420px,calc(100vw-24px))]' : ''} ${place.above ? 'bottom-[calc(100%+6px)]' : 'top-[calc(100%+6px)]'}`}
    >
      {searchable && (
        <>
          <input
            ref={search}
            type="text"
            role="combobox"
            aria-expanded
            aria-controls={`${id}-list`}
            aria-autocomplete="list"
            aria-activedescendant={activeId}
            aria-label={`${t.picker.search}: ${name}`}
            placeholder={t.picker.search}
            autoComplete="off"
            value={query}
            onChange={(event) => {
              setQuery(event.target.value)
              setActive(0)
            }}
            className="h-11 w-full rounded-lg border border-line px-3"
          />
          <p aria-live="polite" className="px-2.5 pt-1.5 pb-1 text-[15px] text-soft">
            {query.trim() ? t.picker.results(visible.length, options.length) : t.picker.choices(options.length)}
          </p>
        </>
      )}
      <ul
        ref={list}
        id={`${id}-list`}
        role="listbox"
        tabIndex={-1}
        aria-label={name}
        aria-multiselectable={multiple ? true : undefined}
        aria-activedescendant={searchable ? undefined : activeId}
        style={{ maxHeight: place.height }}
        className="overflow-y-auto overscroll-contain outline-none"
      >
        {visible.map((option, index) => {
          const chosen = selected.includes(option.value)
          return (
            <li
              key={option.value}
              id={`${id}-${index}`}
              role="option"
              aria-selected={chosen}
              aria-disabled={option.disabled}
              data-active={index === active || undefined}
              onMouseDown={(event) => event.preventDefault()}
              onClick={() => {
                setActive(index)
                choose(option)
              }}
              className={`flex items-center gap-2.5 rounded-md px-2.5 py-2 ${option.disabled ? 'cursor-default text-soft' : 'cursor-pointer hover:bg-mist'} data-active:bg-mist aria-selected:font-semibold`}
            >
              {multiple ? (
                <i aria-hidden className={`grid size-5 flex-none place-items-center rounded-[5px] border-2 ${chosen ? 'border-ink bg-ink text-white' : option.disabled ? 'border-line' : 'border-[#8aa3a1]'}`}>
                  {chosen && <Check size={14} strokeWidth={3.5} />}
                </i>
              ) : (
                <i aria-hidden className="size-5 flex-none">{chosen && <Check size={20} strokeWidth={2.5} />}</i>
              )}
              <span className="flex-1">
                <Highlighted text={option.label} typed={plain(query.trim())} />
              </span>
              {option.detail && <small className="pl-4 text-sm font-normal whitespace-nowrap text-soft">{option.detail}</small>}
            </li>
          )
        })}
        {!visible.length && <li className="max-w-80 px-2.5 py-2 text-soft">{t.picker.none}</li>}
      </ul>
      {multiple && (
        <div className="mt-1.5 flex flex-wrap items-center justify-between gap-2.5 border-t border-line px-0.5 pt-2">
          {selected.length > 1 ? (
            <span role="group" aria-label={t.picker.combine} className="inline-flex overflow-hidden rounded-lg border border-line">
              {(['any', 'all'] as const).map((mode) => (
                <button
                  key={mode}
                  type="button"
                  aria-pressed={multiple.mode === mode}
                  onClick={() => multiple.onModeChange(mode)}
                  className="min-h-11 px-3 -outline-offset-2 aria-pressed:bg-mist aria-pressed:font-semibold"
                >
                  {t.picker[mode]}
                </button>
              ))}
            </span>
          ) : (
            <span className="text-[15px] text-soft">{selected.length ? t.picker.chosen(1) : t.picker.several}</span>
          )}
          <span className="ml-auto flex gap-1">
            {selected.length > 0 && <IconButton icon={RotateCcw} label={t.picker.clear} onClick={() => onChange([])} />}
            <Button look="dark" onClick={onClose}>{t.picker.done}</Button>
          </span>
        </div>
      )}
    </div>
  )
}

function Highlighted({ text, typed }: { text: string; typed: string }) {
  const start = typed ? plain(text).indexOf(typed) : -1
  if (start < 0) return text
  return (
    <>
      {text.slice(0, start)}
      <mark className="rounded-[3px] bg-lit text-inherit">{text.slice(start, start + typed.length)}</mark>
      {text.slice(start + typed.length)}
    </>
  )
}
