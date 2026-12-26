import type { AgentResult, Choices, Evidence, Result, Score } from './api'
import type { Act } from './App'
import { Chart, Legend } from './Chart'
import { filterLogs } from './data'
import { EvidenceView, LogRow } from './Evidence'
import { agentProblem, causeText, clock, fixText, seconds, serviceText, winnerReason, winnerText } from './format'
import { Repair } from './Repair'

interface Props {
  result: Result
  choices: Choices
  evidence: Evidence
  act: Act
  onAgain: () => void
  onShop: () => void
}

export function ResultView({ result, choices, evidence, act, onAgain, onShop }: Props) {
  const finished = result.step === 'finished'
  const cause = `${causeText(choices, result.truth.cause)} (${result.truth.service})`
  return (
    <>
      {finished ? (
        <div className="hero">
          <h1 tabIndex={-1}>{winnerText(result.winner!)}</h1>
          <p className="lead">{winnerReason(result.winner!, result.visitor, result.agent)}</p>
          <button type="button" className="primary big" onClick={onAgain}>Play another round</button>{' '}
          <button type="button" className="big" onClick={onShop}>Back to the shop</button>
        </div>
      ) : (
        <div className="complaint">
          <h1 className="long" tabIndex={-1}>The cause: {cause}</h1>
          <p>Now repair the store. Which fix is right, and who wins, is shown after that.</p>
        </div>
      )}
      <div className={finished ? undefined : 'columns'}>
        <Comparison result={result} choices={choices} />
        {!finished && <Repair result={result} choices={choices} act={act} />}
        <div>
          {finished && <WhatHappened result={result} choices={choices} cause={cause} />}
          {result.live && <Live result={result} />}
          <Clues result={result} evidence={evidence} />
          <AgentDetails agent={result.agent} />
          <details><summary>Look at all the evidence again</summary><EvidenceView evidence={evidence} /></details>
        </div>
      </div>
    </>
  )
}

function Mark({ right }: { right: boolean | null }) {
  if (right === null) return <span className="mark-open">? shown after the repair</span>
  return right ? <span className="mark-right">✓ right</span> : <span className="mark-wrong">✗ wrong</span>
}

function Comparison({ result, choices }: { result: Result; choices: Choices }) {
  const { visitor, agent } = result
  const played = agent.answer !== null
  const speed = (own: Score, other: Score) =>
    own.seconds !== null && other.seconds !== null && own.seconds < other.seconds ? <span className="mark-open">» faster</span> : null
  return (
    <section aria-labelledby="comparison">
      <h2 id="comparison">You and the agent</h2>
      <table className="comparison">
        <thead><tr><td /><th scope="col">You</th><th scope="col">Agent</th></tr></thead>
        <tbody>
          <tr>
            <th scope="row">1. Cause and service</th>
            <td>{causeText(choices, visitor.answer.cause)}<small>Service: {serviceText(choices, visitor.answer.service)}</small><Mark right={visitor.cause_right} /></td>
            <td>{played ? <>{causeText(choices, agent.answer!.cause)}<small>Service: {serviceText(choices, agent.answer!.service)}</small><Mark right={agent.cause_right} /></> : agentProblem(agent.outcome)}</td>
          </tr>
          <tr>
            <th scope="row">2. Fix</th>
            <td>{fixText(choices, visitor.answer.fix)}<Mark right={visitor.fix_right} /></td>
            <td>{played ? <>{fixText(choices, agent.answer!.fix)}<Mark right={agent.fix_right} /></> : 'No answer'}</td>
          </tr>
          <tr>
            <th scope="row">3. Time</th>
            <td>{seconds(visitor.seconds)}{played && speed(visitor, agent)}</td>
            <td>{played ? <>{seconds(agent.seconds)}{speed(agent, visitor)}</> : 'No answer'}</td>
          </tr>
        </tbody>
      </table>
    </section>
  )
}

function WhatHappened({ result, choices, cause }: { result: Result; choices: Choices; cause: string }) {
  const { truth, repaired_by, ended_by_time_limit } = result
  return (
    <section className="answer-box">
      <h2>What really happened</h2>
      <p><b>Cause:</b> {cause}</p>
      <p>{truth.what_happened}</p>
      <p><b>The right fix:</b> {fixText(choices, truth.fix!)}</p>
      <p>
        {repaired_by ? <>The store recovered after this fix: {fixText(choices, repaired_by)}.</>
          : ended_by_time_limit ? 'No fix repaired the store in time. The failure ended at its time limit.'
            : 'No fix repaired the store in this round.'}
        {' '}The game now resets the store in any case.
      </p>
    </section>
  )
}

function Live({ result }: { result: Result }) {
  const { problems, metrics } = result.live!
  return (
    <section aria-labelledby="live">
      <h2 id="live">The store now</h2>
      <p role="status" className="store-state">
        {problems === null ? '? The state of the store is unknown.'
          : problems.length === 0 ? '✓ Orders move normally.' : `! Not normal: ${problems.join(', ')}.`}
      </p>
      <Legend />
      <div className="charts">{metrics.map(metric => <Chart key={metric.name} metric={metric} />)}</div>
    </section>
  )
}

function Clues({ result, evidence }: { result: Result; evidence: Evidence }) {
  return (
    <section aria-labelledby="clues">
      <h2 id="clues">The clues that point to the cause</h2>
      <ol className="clues">
        {result.truth.clues.map(clue => {
          const metric = evidence.metrics.find(one => one.name === clue.metric)
          return (
            <li key={clue.text}>
              <p>{clue.text}</p>
              {metric && <Chart metric={metric} mark={{ at: result.broke_at, label: 'failure starts' }} />}
              {clue.logs && (
                <ol className="logs">
                  <li className="log-edge">The evidence ends at {clock(evidence.end * 1000, true)}</li>
                  {filterLogs(evidence.logs, { service: clue.logs.service, level: clue.logs.level ?? '', text: '' }).slice(0, 5)
                    .map((line, index) => <LogRow key={index} line={line} />)}
                </ol>
              )}
            </li>
          )
        })}
      </ol>
    </section>
  )
}

function AgentDetails({ agent }: { agent: AgentResult }) {
  return (
    <section aria-labelledby="agent">
      <h2 id="agent">How the agent worked</h2>
      {agent.answer ? (
        <>
          <p>{agent.answer.explanation}</p>
          <p>It said its confidence is <b>{agent.answer.confidence}</b>.</p>
          {agent.answer.evidence.length > 0 && <h3>What it quoted</h3>}
          {agent.answer.evidence.map((item, index) => (
            <figure className="quote" key={index}><blockquote>{item.quote}</blockquote><figcaption>{item.meaning}</figcaption></figure>
          ))}
          {!!agent.removed_evidence && <p>{agent.removed_evidence} of its quotes did not match the data and were removed.</p>}
        </>
      ) : <p>{agentProblem(agent.outcome)}</p>}
      {agent.steps.length > 0 && (
        <details>
          <summary>What it looked at ({agent.steps.length})</summary>
          <ol className="agent-steps">
            {agent.steps.map(step => <li key={step.result_id}><code>{step.tool}({Object.entries(step.arguments).map(([name, value]) => `${name}: ${value}`).join(', ')})</code></li>)}
          </ol>
        </details>
      )}
      <p className="quiet">Model: {agent.model}. Requests to it: {agent.requests ?? 0}.</p>
    </section>
  )
}
