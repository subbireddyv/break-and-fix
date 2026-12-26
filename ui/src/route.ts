import type { Service, Stop } from './api'

/** The belts from the shop to inventory, on to payments and back to the finished orders. */
const CORNERS: [number, number][] = [[1.5, 2.45], [8.05, 2.45], [8.05, 8.05], [1.6, 8.05]]
const LENGTHS = CORNERS.slice(1).map(([x, y], index) => Math.abs(x - CORNERS[index]![0]) + Math.abs(y - CORNERS[index]![1]))
export const END = LENGTHS.reduce((sum, length) => sum + length, 0)

/** Where the first waiting parcel stands, and how many stand one behind the other. */
const QUEUES: Record<Service, { front: number; length: number }> = {
  inventory: { front: 6.2, length: 11 },
  payments: { front: LENGTHS[0]! + 3.9, length: 8 },
  orders: { front: END - 0.6, length: 10 },
}
const HIGH = 3
const GAP = 0.5

export interface Spot {
  at: number
  level: number
}

export function pointAt(distance: number): [number, number] {
  let left = Math.min(END, Math.max(0, distance))
  for (const [index, length] of LENGTHS.entries()) {
    const [x, y] = CORNERS[index]!
    const [nextX, nextY] = CORNERS[index + 1]!
    if (left <= length) return [x + ((nextX - x) * left) / length, y + ((nextY - y) * left) / length]
    left -= length
  }
  return CORNERS.at(-1)!
}

export const isWaiting = (stop: Stop): stop is Service => stop in QUEUES

/** The picture has a limited number of places. The real count is always written next to it. */
export const places = (stop: Service) => QUEUES[stop].length * HIGH

/** The place of the order that has this many others in front of it. */
export function queueSpot(stop: Service, ahead: number): Spot {
  const index = Math.min(ahead, places(stop) - 1)
  return { at: QUEUES[stop].front - Math.floor(index / HIGH) * GAP, level: index % HIGH }
}

/** Where a parcel goes next. An order that was sent back ends at payments, which declined it. */
export function destination(stop: Stop, ahead: number): number {
  if (stop === 'confirmed') return END
  return isWaiting(stop) ? queueSpot(stop, ahead).at : QUEUES.payments.front
}

const ENOUGH_TO_NOTICE = 3

/** The stop where the most orders wait, if there are enough to call it a queue. */
export function busiestStop(waiting: Record<Service, number>): Service | null {
  const [stop, count] = (Object.entries(waiting) as [Service, number][]).sort((a, b) => b[1] - a[1])[0]!
  return count >= ENOUGH_TO_NOTICE ? stop : null
}
