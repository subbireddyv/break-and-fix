import { countdown } from './format'

interface Props {
  model: string
  normal: number
  needed: number
  onStart: () => void
}

export function Start({ model, normal, needed, onStart }: Props) {
  const wait = Math.max(0, needed - normal) + 60
  return (
    <>
      <div className="hero">
        <h1 tabIndex={-1}>A store breaks. Can you find the cause before the AI agent does?</h1>
        <p className="lead">
          A small online store runs on this computer. In a moment one real failure will hit it. You get only the complaint of a
          customer and the store's own data. An AI agent gets exactly the same.
        </p>
        <button type="button" className="primary big" onClick={onStart}>Start a round</button>
        <p className="quiet">
          {wait > 60 ? `The evidence will be ready about ${countdown(wait)} minutes after you start. ` : 'The evidence will be ready about a minute after you start. '}
          A round takes about 10 minutes.
        </p>
      </div>
      <Store />
      <section>
        <h2>How a round works</h2>
        <ol className="how">
          <li><b>Read the complaint.</b> Something in the store is broken, and nobody says what.</li>
          <li><b>Look at the evidence.</b> Charts, logs and traces from the last four minutes. You have about five minutes.</li>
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
      <ol className="route">
        <li><b>orders</b><span>accepts the order from the customer</span></li>
        <li><b>inventory</b><span>reserves the items in stock</span></li>
        <li><b>payments</b><span>charges the card</span></li>
        <li><b>orders</b><span>confirms the order</span></li>
      </ol>
      <p>
        The three services do not call each other. They leave messages in Kafka, a kind of mailbox, and each service picks up the
        messages meant for it. Each service also keeps its own tables in a PostgreSQL database.
      </p>
    </section>
  )
}
