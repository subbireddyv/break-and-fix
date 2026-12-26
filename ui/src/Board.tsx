import type { FollowedOrder, LiveOrder, Store } from './api'
import { clock } from './format'
import { stopName } from './plain'

const ROWS = 3

/** The followed order stays on top, also when newer orders came after it. */
export function Board({ store, order }: { store: Store; order: FollowedOrder | null }) {
  const others = store.latest.filter(one => one.id !== order?.id).slice(0, order ? ROWS : ROWS + 1)
  const row = (one: LiveOrder, note?: string) => (
    <tr key={one.id} className={note && 'followed'}>
      <td>{clock(one.placed_at * 1000)}</td>
      <td>{one.sku[0]!.toUpperCase() + one.sku.slice(1)}{note}</td>
      <td>{stopName(one.stop)}</td>
      <td>{one.status}</td>
    </tr>
  )
  return (
    <section className="board">
      <table>
        <caption>Latest orders</caption>
        <thead><tr><th scope="col">Placed (UTC)</th><th scope="col">Item</th><th scope="col">Now at</th><th scope="col">Status</th></tr></thead>
        <tbody>
          {order && row(order, order.own ? ', yours' : ', this one')}
          {others.map(one => row(one))}
        </tbody>
      </table>
    </section>
  )
}
