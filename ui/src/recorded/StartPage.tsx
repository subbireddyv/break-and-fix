import type { ReactNode } from 'react'
import { StoryFrame } from '../StoryFrame'
import { day } from './frames'
import { completeRounds, group, results } from './runs'

export function StartPage({ nav, onWatch }: { nav: ReactNode; onWatch: () => void }) {
  const { runs, totals } = group('recordings')
  const { agent, rules } = results.locked.failures
  return (
    <StoryFrame screen="start" nav={nav} store={null} order={null} now={0}
      words={{
        tone: 'green', title: 'A store breaks. Can an AI fix it?',
        lead: 'A small real store was broken on purpose. An AI looks for the reason and suggests a fix. You decide, and then you see whether it was right.',
      }}
      side={
        <>
          <button type="button" className="primary big" onClick={onWatch}>Watch a recorded round</button>
          <p className="quiet">About two minutes, picked at random from {completeRounds.length} replays.</p>
          <p>
            In a test with five new failures, the AI found the right reason in <b>{agent.cause_right} of {agent.runs}</b> runs. A small program
            with fixed rules found it in <b>{rules.cause_right} of {rules.runs}</b>, but its author knew the planned failures.{' '}
            <a href="#results">See every result</a>
          </p>
          <p className="quiet">
            The rounds below use only the first three failures, on which the AI was improved. There it was right about the reason
            in {totals.cause_right} of {totals.runs}.
          </p>
        </>
      }>
      <section>
        <h2>Or choose a round</h2>
        <ol className="rounds">
          {runs.map(run => (
            <li key={run.round}>
              <a href={`#round-${run.round}`}><b>Round {run.round}</b><span>{run.problem ? 'No full replay' : day(run.at)}</span></a>
            </li>
          ))}
        </ol>
      </section>
      <section className="how-it-works">
        <h2>How it works</h2>
        <p>
          Three small services handle each order and pass it on through Kafka. The AI reads their metrics, logs and traces. It can only look.
          A fix comes from a fixed list and runs only after someone approved it.
        </p>
        <p>In these recordings a script approved the fixes. In the replay you decide first, and then you see what was recorded.</p>
      </section>
    </StoryFrame>
  )
}
