import { useEffect, useState } from 'react'
import { countPatients } from '../services/api'
import type { Answer, Criterion } from '../types/api'

const TYPING_PAUSE_MS = 150

export interface Counted {
  /** The criteria this answer belongs to, which can be older than the ones on screen for an instant. */
  criteria: Criterion[]
  answer: Answer
}

/** Counts again each time the question changes. Keeps the previous answer on screen meanwhile. */
export function useCount(criteria: Criterion[], dataVersion: number) {
  const question = JSON.stringify(criteria)
  const [counted, setCounted] = useState<Counted | null>(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    const controller = new AbortController()
    const timer = setTimeout(async () => {
      const asked = JSON.parse(question) as Criterion[]
      try {
        const answer = await countPatients(asked, controller.signal)
        setCounted({ criteria: asked, answer })
        setFailed(false)
      } catch {
        if (!controller.signal.aborted) setFailed(true)
      }
    }, TYPING_PAUSE_MS)
    return () => {
      clearTimeout(timer)
      controller.abort()
    }
  }, [question, dataVersion])

  return { counted, failed }
}
