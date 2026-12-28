import { useReducedMotion } from 'motion/react'
import { useEffect, useRef } from 'react'
import { useLanguage } from '../../../contexts/LanguageContext'

const DARK = [56, 105, 111] as const
const REFUSED = [34, 77, 82] as const
const LIT = [255, 190, 61] as const
const FADE_MS = 320
const SPREAD_MS = 380

/** Position in a random order for each dot. Nothing links a dot to a patient. */
function shuffledRanks(size: number) {
  const ranks = Uint32Array.from({ length: size }, (_, index) => index)
  for (let i = size - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1))
    ;[ranks[i], ranks[j]] = [ranks[j]!, ranks[i]!]
  }
  return ranks
}

interface Props {
  total: number
  /** How many dots are lit. Null when the answer is refused: every dot goes dark. */
  lit: number | null
}

/** One dot per patient, as many yellow ones as the answer, placed at random. */
export function DotField({ total, lit }: Props) {
  const { t } = useLanguage()
  const canvas = useRef<HTMLCanvasElement>(null)
  const light = useRef(new Float32Array(0)) // 0 is dark, 1 is lit, for each dot
  const ranks = useRef(new Uint32Array(0))
  const still = useReducedMotion()

  useEffect(() => {
    const element = canvas.current
    const context = element?.getContext('2d')
    if (!element || !context) return
    if (ranks.current.length !== total) {
      ranks.current = shuffledRanks(total)
      light.current = new Float32Array(total)
    }

    const base = lit === null ? REFUSED : DARK
    const from = light.current.slice()
    const start = performance.now()
    let frame = 0

    const draw = () => {
      const { clientWidth: width, clientHeight: height } = element
      const scale = devicePixelRatio || 1
      if (element.width !== width * scale || element.height !== height * scale) {
        element.width = width * scale
        element.height = height * scale
      }
      context.setTransform(scale, 0, 0, scale, 0, 0)
      context.clearRect(0, 0, width, height)
      const columns = Math.max(1, Math.floor(width / Math.sqrt((width * height) / total)))
      const stepX = width / columns
      const stepY = height / Math.ceil(total / columns)
      const size = Math.min(stepX, stepY)
      for (let i = 0; i < total; i++) {
        const level = light.current[i]!
        const mix = (channel: 0 | 1 | 2) => Math.round(base[channel] + (LIT[channel] - base[channel]) * level)
        context.fillStyle = `rgb(${mix(0)} ${mix(1)} ${mix(2)})`
        context.beginPath()
        context.arc(((i % columns) + 0.5) * stepX, (Math.floor(i / columns) + 0.5) * stepY, size * (0.2 + 0.17 * level), 0, 7)
        context.fill()
      }
    }

    const step = (now: number) => {
      const elapsed = still ? Infinity : now - start
      for (let i = 0; i < total; i++) {
        const target = ranks.current[i]! < (lit ?? 0) ? 1 : 0
        const delay = (((i * 7919) % 101) / 101) * SPREAD_MS // dots do not all change at once
        const progress = Math.min(1, Math.max(0, (elapsed - delay) / FADE_MS))
        light.current[i] = from[i]! + (target - from[i]!) * progress
      }
      draw()
      if (elapsed < FADE_MS + SPREAD_MS) frame = requestAnimationFrame(step)
    }
    frame = requestAnimationFrame(step)

    const resize = new ResizeObserver(draw)
    resize.observe(element)
    return () => {
      cancelAnimationFrame(frame)
      resize.disconnect()
    }
  }, [total, lit, still])

  return <canvas ref={canvas} role="img" aria-label={t.result.dots} className="block h-44 w-full wide:h-[230px]" />
}
