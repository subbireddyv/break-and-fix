import { memo, type ReactNode } from 'react'
import type { FollowedOrder, Service, Store } from './api'
import { stopName } from './plain'
import { busiestStop, isWaiting, places, pointAt, queueSpot } from './route'
import { useMedia } from './useMedia'
import { useParcels } from './useParcels'

type Faces = [top: string, left: string, right: string]
type Point = [x: number, y: number, z: number]

const INK = '#16201b'
const WHITE: Faces = ['#ffffff', '#bccac1', '#a3b4aa']
const CARDBOARD: Faces = ['#ecd2a8', '#cfa870', '#b58c54']
const BLUE: Faces = ['#4a8ee0', '#0a57b5', '#07418a']
const BELT: Faces = ['#3b4a42', '#26322c', INK]
const WALL: Faces = ['#ffffff', '#f3f6f3', '#d3ddd6']
const RACK: Faces = ['#8fa196', '#66786d', '#52635a']
const WARNING: Faces = ['#ffffff', 'url(#warning-left)', 'url(#warning-right)']

const BELT_HEIGHT = 0.52
const PARCEL = 0.46
const LEVEL = 0.37

interface Size {
  phone: boolean
  width: number
  height: number
  unit: number
  left: number
  top: number
}

const COMPUTER: Size = { phone: false, width: 930, height: 680, unit: 50, left: 452, top: 150 }
const PHONE: Size = { phone: true, width: 390, height: 340, unit: 21.8, left: 195, top: 64 }

/** Turns a place in the model into a place on the screen. */
function project(size: Size, [x, y, z]: Point): [number, number] {
  return [size.left + (x - y) * size.unit * 0.866, size.top + (x + y) * size.unit * 0.5 - z * size.unit]
}

function Flat({ size, points, fill }: { size: Size; points: Point[]; fill: string }) {
  return <polygon points={points.map(point => project(size, point).map(value => value.toFixed(1)).join()).join(' ')} fill={fill} />
}

interface BoxProps {
  size: Size
  at: Point
  by: Point
  faces: Faces
}

function Box({ size, at: [x, y, z], by: [w, d, h], faces: [top, left, right] }: BoxProps) {
  return (
    <>
      <Flat size={size} fill={left} points={[[x, y + d, z], [x + w, y + d, z], [x + w, y + d, z + h], [x, y + d, z + h]]} />
      <Flat size={size} fill={right} points={[[x + w, y, z], [x + w, y + d, z], [x + w, y + d, z + h], [x + w, y, z + h]]} />
      <Flat size={size} fill={top} points={[[x, y, z + h], [x + w, y, z + h], [x + w, y + d, z + h], [x, y + d, z + h]]} />
    </>
  )
}

function ParcelBox({ size, at: [x, y, z], own = false }: { size: Size; at: Point; own?: boolean }) {
  const half = PARCEL / 2
  const top = z + PARCEL * 0.8
  return (
    <>
      <Box size={size} at={[x - half, y - half, z]} by={[PARCEL, PARCEL, PARCEL * 0.8]} faces={own ? BLUE : CARDBOARD} />
      <Flat size={size} fill={own ? '#d5e5fa' : '#fbeed6'} points={[[x - 0.06, y - half, top], [x + 0.06, y - half, top], [x + 0.06, y + half, top], [x - 0.06, y + half, top]]} />
    </>
  )
}

function Belt({ size, at: [x, y], long, down = false }: { size: Size; at: [number, number]; long: number; down?: boolean }) {
  const wide = 0.7
  const lines = Array.from({ length: Math.floor((long - 0.35) / 0.5) + 1 }, (_, index) => 0.35 + index * 0.5).filter(place => place < long)
  return (
    <>
      <Box size={size} at={[x, y, 0]} by={down ? [wide, long, BELT_HEIGHT] : [long, wide, BELT_HEIGHT]} faces={BELT} />
      {lines.map(place => {
        const [a, b, c, e] = down ? [x + 0.06, y + place, x + wide - 0.06, y + place + 0.05] : [x + place, y + 0.06, x + place + 0.05, y + wide - 0.06]
        return <Flat key={place} size={size} fill="#5a6a61" points={[[a, b, BELT_HEIGHT], [c, b, BELT_HEIGHT], [c, e, BELT_HEIGHT], [a, e, BELT_HEIGHT]]} />
      })}
    </>
  )
}

const THREE = [0, 1, 2]

const Buildings = memo(function Buildings({ size, busy }: { size: Size; busy: Service | null }) {
  const platform = (x: number, y: number, name?: Service) => <Box size={size} at={[x, y, 0]} by={[3.4, 3.4, 0.42]} faces={name && name === busy ? WARNING : WHITE} />
  const flat = (points: Point[], fill: string, key?: number) => <Flat key={key} size={size} points={points} fill={fill} />
  const stripe = size.phone ? 14 : 26
  return (
    <>
      <defs>
        {([['left', -35, '#ffc20e'], ['right', 35, '#e5ab00']] as const).map(([side, skew, yellow]) => (
          <pattern key={side} id={`warning-${side}`} width={stripe} height="20" patternUnits="userSpaceOnUse" patternTransform={`skewX(${skew})`}>
            <rect width={stripe} height="20" fill={yellow} /><rect width={stripe / 2} height="20" fill={INK} />
          </pattern>
        ))}
      </defs>
      {platform(0, 0, 'orders')}
      <Box size={size} at={[0.4, 0.4, 0.42]} by={[2.5, 1, 1.5]} faces={WALL} />
      {flat([[0.7, 1.4, 0.5], [1.5, 1.4, 0.5], [1.5, 1.4, 1.4], [0.7, 1.4, 1.4]], INK)}
      {flat([[1.7, 1.4, 0.85], [2.7, 1.4, 0.85], [2.7, 1.4, 1.4], [1.7, 1.4, 1.4]], '#a9dcbd')}
      {[0, 1, 2, 3, 4, 5].map(index => {
        const x = 0.3 + index * 0.45
        return flat([[x, 1.4, 1.95], [x + 0.45, 1.4, 1.95], [x + 0.45, 2, 1.6], [x, 2, 1.6]], index % 2 ? '#ffffff' : '#00713a', index)
      })}
      {platform(6, 0, 'inventory')}
      <Box size={size} at={[6.3, 0.35, 0.42]} by={[2.7, 0.75, 0.08]} faces={RACK} />
      {THREE.map(row => (
        <g key={row}>
          <Box size={size} at={[6.3, 0.35, 0.44 + row * 0.72]} by={[2.7, 0.75, 0.07]} faces={RACK} />
          {[0, 1, 2, 3].filter(place => row !== 1 || place !== 2).map(place => <ParcelBox key={place} size={size} at={[6.68 + place * 0.65, 0.75, 0.51 + row * 0.72]} />)}
        </g>
      ))}
      <Box size={size} at={[6.3, 0.35, 0.42]} by={[0.07, 0.75, 2.25]} faces={RACK} />
      <Box size={size} at={[8.93, 0.35, 0.42]} by={[0.07, 0.75, 2.25]} faces={RACK} />
      <Belt size={size} at={[1.2, 2.1]} long={7.2} />
      {platform(0, 6)}
      <Box size={size} at={[0.5, 6.4, 0.42]} by={[1.9, 0.9, 1.8]} faces={WALL} />
      {flat([[1, 7.3, 0.42], [1.8, 7.3, 0.42], [1.8, 7.3, 1.75], [1, 7.3, 1.75]], '#00713a')}
      {flat([[2.4, 6.4, 2.2], [2.4, 7.3, 2.2], [2.4, 6.85, 2.8]], '#d3ddd6')}
      {flat([[0.35, 7.45, 2.12], [2.5, 7.45, 2.12], [2.5, 6.85, 2.85], [0.35, 6.85, 2.85]], '#26322c')}
      {platform(6, 6, 'payments')}
      <Belt size={size} at={[7.7, 2.1]} long={6.3} down />
      <Box size={size} at={[6.4, 6.5, 0.42]} by={[1, 1.1, 1.75]} faces={BELT} />
      {flat([[6.55, 7.6, 1.45], [7.25, 7.6, 1.45], [7.25, 7.6, 2], [6.55, 7.6, 2]], '#a9dcbd')}
      {THREE.flatMap(row => THREE.map(column => {
        const [x, z] = [6.58 + column * 0.24, 1.2 - row * 0.24]
        return flat([[x, 7.6, z], [x + 0.16, 7.6, z], [x + 0.16, 7.6, z + 0.12], [x, 7.6, z + 0.12]], '#e9efea', row * 3 + column)
      }))}
      <Belt size={size} at={[1.2, 7.7]} long={7.2} />
    </>
  )
})

function Sign({ at: [x, y], anchor = 'middle', name, does, count, phone }: {
  at: [number, number]; anchor?: 'start' | 'middle' | 'end'; name: string; does: string; count: number | null; phone: boolean
}) {
  const big = phone ? 27 : 54
  const small = phone ? 13 : 19
  return (
    <g textAnchor={anchor} fontWeight="800">
      <text x={x} y={y} fontSize={phone ? 14 : 22}>{name}</text>
      {count !== null ? (
        <>
          <text x={x} y={y + big * 0.95} fontSize={big} letterSpacing="-1">{count}</text>
          <text x={x} y={y + big * 0.95 + small * 1.25} fontSize={small} fontWeight="700">orders wait here</text>
        </>
      ) : !phone && <text x={x} y={y + 22} fontSize="17" fontWeight="500">{does}</text>}
    </g>
  )
}

function Signs({ size, busy, waiting }: { size: Size; busy: Service | null; waiting: Record<Service, number> }) {
  const { phone } = size
  const count = (stop: Service) => (stop === busy ? waiting[stop] : null)
  const place = (computer: Point, small: Point) => project(size, phone ? small : computer)
  const inventory = place([7.7, 0, 3.65], [7.9, 0, 2.75])
  // Three lines need more room above the shelf than two.
  const raised: [number, number] = busy === 'inventory' ? [phone ? size.width - 4 : inventory[0], inventory[1] - (phone ? 46 : 52)] : inventory
  return (
    <>
      <Sign at={place([1.6, 0, 3.35], [1.6, 0, 2.7])} name="Orders" does="takes the order" count={busy === 'orders' ? waiting.orders : null} phone={phone} />
      <Sign at={raised} anchor={phone && busy === 'inventory' ? 'end' : 'middle'} name="Inventory" does="sets the item aside" count={count('inventory')} phone={phone} />
      <Sign at={place([0.5, 9.4, -1], [1.7, 9.4, -1.2])} name="Confirmed" does="the order is done" count={null} phone={phone} />
      <Sign at={place([9.75, 6.6, -0.2], [9.7, 6.5, -0.95])} anchor="start" name="Payments" does="charges the card" count={count('payments')} phone={phone} />
    </>
  )
}

function Tag({ size, at, text }: { size: Size; at: Point; text: string }) {
  const [x, y] = project(size, at)
  const [width, height, aside, up, font] = size.phone ? [text.length * 9 + 8, 21, 30, 46, 14] : [text.length * 13 + 14, 34, 52, 92, 21]
  const [left, top] = [Math.max(width / 2 + 2, x - aside), y - up]
  return (
    <>
      <path d={`M${x} ${y + 4}L${left} ${top}`} stroke={BLUE[1]} strokeWidth={size.phone ? 2 : 3.5} />
      <rect x={left - width / 2} y={top - height / 2} width={width} height={height} rx="4" fill={BLUE[1]} />
      <text x={left} y={top + font * 0.36} textAnchor="middle" fill="#ffffff" fontWeight="800" fontSize={font}>{text}</text>
    </>
  )
}

const EMPTY = { orders: 0, inventory: 0, payments: 0 }

/** Says the same as the picture, for people who do not see it. */
export function describe(waiting: Record<Service, number>, order: FollowedOrder | null): string {
  const busy = busiestStop(waiting)
  const queue = busy ? `${waiting[busy]} orders wait at ${stopName(busy)}.` : 'No orders are waiting.'
  return `The store: orders move from Orders to Inventory and Payments until they are confirmed. ${queue}${order ? ` ${order.own ? 'Your' : 'The followed'} order: ${stopName(order.stop)}.` : ''}`
}

/** The model store. Everything that moves or waits in it is a real order. */
export function Scene({ store, order, now }: { store: Store | null; order: FollowedOrder | null; now: number }) {
  const size = useMedia('(max-width: 700px)') ? PHONE : COMPUTER
  const still = useMedia('(prefers-reduced-motion: reduce)')
  const parcels = useParcels(store, order, now, still)
  const waiting = store?.waiting ?? EMPTY
  const busy = busiestStop(waiting)
  const own = parcels.find(parcel => parcel.own)
  const ownPlace = order && isWaiting(order.stop) && own && own.at >= own.target ? Math.min(order.ahead, places(order.stop) - 1) : null

  const things: { key: string; at: Point; own: boolean }[] = []
  for (const stop of Object.keys(waiting) as Service[]) {
    for (let index = 0; index < Math.min(waiting[stop], places(stop)); index++) {
      if (stop === order?.stop && index === ownPlace) continue
      const spot = queueSpot(stop, index)
      things.push({ key: `${stop}-${index}`, at: [...pointAt(spot.at), BELT_HEIGHT + spot.level * LEVEL], own: false })
    }
  }
  for (const parcel of parcels) {
    const level = parcel.own && ownPlace !== null ? queueSpot(order!.stop as Service, ownPlace).level : 0
    things.push({ key: parcel.id, at: [...pointAt(parcel.at), BELT_HEIGHT + level * LEVEL], own: parcel.own })
  }
  // What is further away is drawn first.
  things.sort((a, b) => a.at[0] + a.at[1] - (b.at[0] + b.at[1]) || a.at[2] - b.at[2])
  const mine = things.find(thing => thing.own)

  return (
    <Drawing size={size} label={describe(waiting, order)}>
      <Buildings size={size} busy={busy} />
      {things.map(thing => <ParcelBox key={thing.key} size={size} at={thing.at} own={thing.own} />)}
      <Signs size={size} busy={busy} waiting={waiting} />
      {mine && <Tag size={size} at={[mine.at[0], mine.at[1], mine.at[2] + PARCEL]} text={order?.own ? 'Yours' : 'This one'} />}
    </Drawing>
  )
}

function Drawing({ size, label, children }: { size: Size; label: string; children: ReactNode }) {
  return <svg className="scene" viewBox={`0 0 ${size.width} ${size.height}`} role="img" aria-label={label} fill={INK}>{children}</svg>
}
