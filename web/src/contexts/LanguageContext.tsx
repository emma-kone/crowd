import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
import { TEXTS, type Language, type Texts } from '../constants/texts'

interface LanguageValue {
  language: Language
  t: Texts
  /** Formats a number the way the language writes it: 3,539 or 3 539. */
  format: (value: number) => string
  switchLanguage: () => void
}

const LanguageContext = createContext<LanguageValue | null>(null)
const STORAGE_KEY = 'crowd-language'

const firstLanguage = (): Language =>
  (localStorage.getItem(STORAGE_KEY) ?? navigator.language).startsWith('fr') ? 'fr' : 'en'

export function LanguageProvider({ children }: { children: ReactNode }) {
  const [language, setLanguage] = useState(firstLanguage)

  useEffect(() => {
    localStorage.setItem(STORAGE_KEY, language)
    document.documentElement.lang = language
  }, [language])

  const value: LanguageValue = {
    language,
    t: TEXTS[language],
    format: (number) => number.toLocaleString(language),
    switchLanguage: () => setLanguage((current) => (current === 'fr' ? 'en' : 'fr')),
  }
  return <LanguageContext value={value}>{children}</LanguageContext>
}

export function useLanguage() {
  const value = useContext(LanguageContext)
  if (!value) throw new Error('useLanguage must be used inside LanguageProvider')
  return value
}
