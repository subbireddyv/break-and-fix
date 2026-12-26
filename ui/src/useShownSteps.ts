import { useEffect, useState } from 'react'

const MILLISECONDS_PER_STEP = 900

/** The agent does several checks at once. They appear one after the other, so that people can read them. */
export function useShownSteps(count: number, investigating: boolean, still: boolean): number {
  // Someone who opens the page after the investigation does not have to watch it again.
  const [shown, setShown] = useState(investigating && !still ? 0 : count)
  useEffect(() => {
    // A new round starts again at the first check.
    if (count === 0) setShown(0)
    if (still || shown >= count) return
    const timer = window.setTimeout(() => setShown(shown + 1), MILLISECONDS_PER_STEP)
    return () => window.clearTimeout(timer)
  }, [shown, count, still])
  return still ? count : Math.min(shown, count)
}
