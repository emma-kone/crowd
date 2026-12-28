import { useEffect, useState } from 'react'

/** Loads something once, when the screen opens. `load` must be a stable function. */
export function useLoaded<T>(load: () => Promise<T>) {
  const [data, setData] = useState<T | null>(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    load().then(setData, () => setFailed(true))
  }, [load])

  return { data, failed }
}
