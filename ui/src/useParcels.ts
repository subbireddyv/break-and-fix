import { useEffect, useRef, useState } from 'react'
import type { FollowedOrder, LiveOrder, Store } from './api'
import { END, destination, isWaiting } from './route'

/** A real order needs a fraction of a second. The page shows it slower and says so. */
const SPEED = 3.2
const NEW_FOR_SECONDS = 4

export interface Parcel {
  id: string
  own: boolean
  at: number
  target: number
  waits: boolean
}

/** Moves a parcel for each of the latest real orders. A parcel that waits in a queue is part of the drawn queue instead. */
export function useParcels(store: Store | null, order: FollowedOrder | null, now: number, still: boolean): Parcel[] {
  const parcels = useRef(new Map<string, Parcel>())
  const [shown, setShown] = useState<Parcel[]>([])

  useEffect(() => {
    if (!store) {
      parcels.current.clear()
      return
    }
    const known = parcels.current
    const update = (one: LiveOrder, own: boolean, ahead: number) => {
      const target = destination(one.stop, ahead)
      const parcel = known.get(one.id)
      const at = parcel?.at ?? (now - one.placed_at < NEW_FOR_SECONDS ? 0 : target)
      if (!parcel && !own && at === target) return
      known.set(one.id, { id: one.id, own, target, at: still ? target : Math.min(at, target), waits: isWaiting(one.stop) })
    }
    if (order) update(order, true, order.ahead)
    for (const one of store.latest) if (one.id !== order?.id) update(one, false, isWaiting(one.stop) ? store.waiting[one.stop] : 0)
    for (const [id, parcel] of known) if (parcel.own && id !== order?.id) known.delete(id)
  }, [store, order, now, still])

  useEffect(() => {
    let frame: number
    let before = performance.now()
    function move(time: number) {
      const step = still ? END : ((time - before) / 1000) * SPEED
      before = time
      for (const [id, parcel] of parcels.current) {
        parcel.at = Math.min(parcel.target, parcel.at + step)
        if (parcel.at === parcel.target && !parcel.own && !parcel.waits) parcels.current.delete(id)
      }
      setShown([...parcels.current.values()].filter(parcel => parcel.own || parcel.at < parcel.target).map(parcel => ({ ...parcel })))
      if (!still) frame = requestAnimationFrame(move)
    }
    frame = requestAnimationFrame(move)
    return () => cancelAnimationFrame(frame)
    // Without movement the picture only changes when the store does.
  }, [still, still && store, still && order])

  return shown
}
