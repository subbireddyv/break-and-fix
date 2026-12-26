import { useState } from 'react'
import type { Wait } from './api'
import { Scene } from './Scene'
import { WaitChoice } from './WaitChoice'

interface Props {
  model: string
  normal: number
  needed: Record<Wait, number>
  onStart: (wait: Wait) => void
}

const SECONDS_FROM_BREAK_TO_EVIDENCE = 60

export function Start({ model, normal, needed, onStart }: Props) {
  const [wait, setWait] = useState<Wait>('quick')
  return (
    <>
      <div className="hero">
        <h1 tabIndex={-1}>Find the cause before the AI does.</h1>
        <p className="lead">
          A small online store runs on this computer. In a moment one real failure will hit it. You get only the complaint of a
          customer and the store's own data. An AI agent gets exactly the same.
        </p>
      </div>
      <WaitChoice {...{ wait, normal, needed }} after={SECONDS_FROM_BREAK_TO_EVIDENCE} ready="ready" onChange={setWait} />
      <button type="button" className="primary big" onClick={() => onStart(wait)}>Start a round</button>
      <p className="quiet">You then have about five minutes to answer.</p>
      <Store />
      <section>
        <h2>How a round works</h2>
        <ol className="how">
          <li><b>Read the complaint.</b> Something in the store is broken, and nobody says what.</li>
          <li><b>Look at the evidence.</b> Charts, logs and traces from the last minutes. You have about five minutes.</li>
          <li><b>Give your answer.</b> Pick a cause, a service and a fix from the lists. "Not sure" is allowed.</li>
          <li><b>See the agent's answer.</b> It stays hidden on the server until you have given yours.</li>
          <li><b>Repair the store.</b> Approve a fix and watch whether the orders move again. You can try up to three.</li>
        </ol>
        <p>The right cause and service count first, then the right fix, then speed.</p>
        <p className="quiet">The agent uses the model {model}. It can be wrong.</p>
      </section>
    </>
  )
}

export function Store() {
  return (
    <section className="store" aria-labelledby="store-heading">
      <h2 id="store-heading">The way of an order</h2>
      <Scene store={null} order={null} now={0} />
      <p className="quiet">This is only a drawing. It does not show what happens in the store now.</p>
      <p>
        The three services do not call each other. They leave messages in Kafka, a kind of mailbox, and each service picks up the
        messages meant for it. Each service also keeps its own tables in a PostgreSQL database.
      </p>
    </section>
  )
}
