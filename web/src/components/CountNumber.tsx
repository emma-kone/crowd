import { animate, useReducedMotion } from 'motion/react'
import { useEffect, useRef } from 'react'
import { useLanguage } from '../contexts/LanguageContext'

/** A number that counts up or down to its new value. */
export function CountNumber({ value }: { value: number }) {
  const { format } = useLanguage()
  const element = useRef<HTMLSpanElement>(null)
  const shown = useRef(value)
  const still = useReducedMotion()

  useEffect(() => {
    const controls = animate(shown.current, value, {
      duration: still ? 0 : 0.45,
      ease: [0.2, 0.8, 0.2, 1],
      onUpdate: (latest) => {
        shown.current = latest
        if (element.current) element.current.textContent = format(Math.round(latest))
      },
    })
    return () => controls.stop()
  }, [value, still, format])

  return <span ref={element}>{format(value)}</span>
}
