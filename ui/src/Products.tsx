import type { Sku } from './api'

export const PRODUCTS: { sku: Sku; name: string }[] = [
  { sku: 'keyboard', name: 'Keyboard' },
  { sku: 'mouse', name: 'Mouse' },
  { sku: 'monitor', name: 'Monitor' },
]

export function Products({ onBuy, disabled }: { onBuy: (sku: Sku) => void; disabled: boolean }) {
  return (
    <ul className="products">
      {PRODUCTS.map(({ sku, name }) => (
        <li key={sku}>
          <Picture sku={sku} />
          <b>{name}</b>
          <button type="button" className="primary" disabled={disabled} onClick={() => onBuy(sku)}>Buy<span className="hidden"> the {sku}</span></button>
        </li>
      ))}
    </ul>
  )
}

const [INK, BODY, KEY, ACCENT] = ['#16201b', '#ffffff', '#a9dcbd', '#00713a']

function Picture({ sku }: { sku: Sku }) {
  return <svg viewBox="0 0 140 100" aria-hidden="true">{sku === 'keyboard' ? <Keyboard /> : sku === 'mouse' ? <Mouse /> : <Monitor />}</svg>
}

function Keyboard() {
  const keys = Array.from({ length: 4 }, (_, row) => Array.from({ length: 11 }, (_, column) => [row, column] as const)).flat()
  return (
    <>
      <rect x="8" y="30" width="124" height="48" rx="7" fill={INK} />
      <rect x="8" y="27" width="124" height="46" rx="7" fill={BODY} stroke={INK} strokeWidth="2" />
      {keys.filter(([row, column]) => row !== 3 || column < 3 || column > 7).map(([row, column]) => (
        <rect key={`${row}-${column}`} x={14.5 + column * 10.3} y={32 + row * 9.4} width="8.6" height="7.6" rx="1.8"
          fill={(row === 0 && column === 0) || (row === 2 && column === 10) ? ACCENT : KEY} />
      ))}
      <rect x="45.4" y="60.2" width="49.8" height="7.6" rx="1.8" fill={KEY} />
    </>
  )
}

function Mouse() {
  return (
    <>
      <path d="M70 20 C70 8 84 12 88 2" fill="none" stroke={INK} strokeWidth="3" />
      <rect x="45" y="20" width="50" height="76" rx="25" fill={INK} />
      <rect x="45" y="17" width="50" height="76" rx="25" fill={BODY} stroke={INK} strokeWidth="2" />
      <path d="M70 17 V46 M45.5 46 H94.5" stroke={KEY} strokeWidth="2.5" fill="none" />
      <rect x="66" y="25" width="8" height="15" rx="4" fill={ACCENT} />
    </>
  )
}

function Monitor() {
  return (
    <>
      <path d="M58 78 h24 l4 14 h-32z" fill={KEY} />
      <rect x="42" y="90" width="56" height="6" rx="3" fill={INK} />
      <rect x="12" y="6" width="116" height="74" rx="6" fill={INK} />
      <rect x="17" y="11" width="106" height="60" rx="2" fill={BODY} />
      <path d="M17 57 L44 38 L64 52 L92 25 L123 46 V71 H17z" fill={KEY} />
      <circle cx="43" cy="25" r="6" fill={ACCENT} />
    </>
  )
}
