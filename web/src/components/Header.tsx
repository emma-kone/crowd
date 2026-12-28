import { Languages } from 'lucide-react'
import { useEffect, useRef } from 'react'
import { useLanguage } from '../contexts/LanguageContext'
import type { Tab } from '../hooks/useTab'

interface Props {
  tab: Tab
  groupCount: number
}

export function Header({ tab, groupCount }: Props) {
  const { t, language, switchLanguage } = useLanguage()
  const nav = useRef<HTMLElement>(null)
  // On a phone the tabs scroll sideways: keep the open one in view.
  useEffect(() => {
    nav.current?.querySelector('[aria-current]')?.scrollIntoView({ block: 'nearest', inline: 'center' })
  }, [tab])

  const link = (target: Tab) => (
    <a
      href={`#${target}`}
      aria-current={tab === target ? 'page' : undefined}
      className="border-b-3 border-transparent px-0.5 py-3.5 whitespace-nowrap text-soft hover:text-ink aria-[current=page]:border-lit aria-[current=page]:font-semibold aria-[current=page]:text-ink wide:py-5"
    >
      {t.tabs[target]}
      {target === 'groups' && groupCount > 0 && ` (${groupCount})`}
    </a>
  )
  return (
    <header className="flex flex-wrap items-center gap-x-8 border-b border-line bg-white px-5 wide:px-10">
      <b className="py-2 text-2xl tracking-tight">Crowd</b>
      <nav ref={nav} aria-label={t.screens} className="order-3 -mx-5 flex w-[calc(100%+2.5rem)] items-center gap-6 overflow-x-auto px-5 [scrollbar-width:none] wide:order-none wide:mx-0 wide:w-auto wide:gap-7 wide:px-0">
        {link('search')}
        {link('groups')}
        <span aria-hidden className="h-5 border-l border-line" />
        {link('cleaning')}
        {link('security')}
      </nav>
      <button
        type="button"
        onClick={switchLanguage}
        aria-label={t.otherLanguage}
        title={t.otherLanguage}
        className="ml-auto inline-flex min-h-11 items-center gap-2 rounded-lg px-3 text-soft transition-colors hover:bg-hover hover:text-ink"
      >
        <Languages aria-hidden size={20} />
        <span className="uppercase">{language === 'fr' ? 'en' : 'fr'}</span>
      </button>
    </header>
  )
}
