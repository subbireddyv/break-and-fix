import type { AgentStep, Decision } from './api'
import { Chart, Legend } from './Chart'
import { seconds } from './format'
import { finding, toMetric } from './plain'

export function CheckList({ steps }: { steps: AgentStep[] }) {
  return (
    <ol className="checks" aria-live="polite">
      {steps.map(step => {
        const { question, result, changed, values } = finding(step)
        return (
          <li key={step.id} className={changed ? 'changed' : undefined}>
            <div>{question}<span>{result}</span></div>
            {values.length > 1 && <Spark values={values} />}
          </li>
        )
      })}
    </ol>
  )
}

function Spark({ values }: { values: number[] }) {
  const [width, height] = [84, 26]
  const top = Math.max(...values, 0.001)
  const points = values.map((value, index) => `${2 + (index * (width - 4)) / (values.length - 1)},${(height - 3 - (value / top) * (height - 6)).toFixed(1)}`)
  return <svg className="spark" width={width} height={height} aria-hidden="true"><polyline points={points.join(' ')} /></svg>
}

/** The explanation of the agent and what it quoted. The quotes were checked against the data by the agent's program. */
export function Reasons({ state }: { state: Decision }) {
  const { answer, seconds: took, removed_evidence } = state.agent
  if (!answer) return null
  const quoted = answer.evidence.map(item => ({ item, step: state.steps.find(step => step.id === item.result_id) }))
  const metrics = new Map(quoted.flatMap(({ item, step }) => (step?.series && Object.keys(step.series).length ? [[String(step.arguments.name), { item, step }] as const] : [])))
  const texts = quoted.filter(({ step }) => !step?.series)
  return (
    <section className="reasons" aria-labelledby="reasons">
      <h2 id="reasons">Why it thinks so</h2>
      <p>{answer.explanation}</p>
      {metrics.size > 0 && <Legend />}
      <div className="charts">
        {[...metrics].map(([name, { item, step }]) => (
          <div key={name}><Chart metric={toMetric(step)} />{item.meaning && <p className="quiet">The AI says: {item.meaning}</p>}</div>
        ))}
      </div>
      {texts.map(({ item }, index) => <figure className="quote" key={index}><blockquote>{item.quote}</blockquote><figcaption>{item.meaning}</figcaption></figure>)}
      <p className="quiet">
        It needed {seconds(took)} and {state.steps.length} checks. The page shows its checks slower.
        {!!removed_evidence && ` ${removed_evidence} of its quotes did not match the data and were removed.`}
      </p>
    </section>
  )
}
