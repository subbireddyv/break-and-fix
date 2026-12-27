import { plainCause, plainFix } from '../plain'
import { REPOSITORY } from './links'
import { Mark } from './Mark'
import { day } from './frames'
import { words, type LockedRun, type LockedTest, type SideBySide } from './runs'

const share = (right: number, runs: number) => `${right} of ${runs}`

/** The test that came last and was fair to both sides, so it stands before everything else. */
export function Locked({ test }: { test: LockedTest }) {
  const { failures, healthy, misses } = test
  return (
    <>
      <section>
        <h2>The locked test: five new failures</h2>
        <p>
          The AI was locked first and then tested on five failures that it had never seen. A small program with fixed rules got the same
          data and the same lists to choose from.
        </p>
        <table className="versus main">
          <thead><tr><th scope="col">Result</th><th scope="col">AI</th><th scope="col">Fixed rules</th></tr></thead>
          <tbody>
            <Line name="Right reason" both={failures} value={one => share(one.cause_right, one.runs)} />
            <Line name="Right fix" both={failures} value={one => share(one.fix_right, one.runs)} />
            <Line name="Wrong reason with high confidence" both={failures} value={one => one.cause_wrong_but_sure} />
            <Line name="Not sure" both={failures} value={one => one.not_sure} />
            <Line name="No answer" both={failures} value={one => one.no_answer} />
            <Line name="Healthy store: said that nothing is wrong" both={healthy} value={one => share(one.cause_right, one.runs)} />
          </tbody>
        </table>
        <p className="warning">
          <b>The fixed rules did better than the AI.</b> But their author knew which failures were planned. So this does not show how fixed
          rules would do on a problem that nobody expected.
        </p>
      </section>
      <section>
        <h2>What this shows</h2>
        <ul>
          <li>
            The AI often did not look in the right place. In {misses.never_opened} of the {misses.runs} runs in which it missed the reason, it
            never opened the data that shows it.
          </li>
          <li>
            It repeated itself. In these {misses.runs} runs, {misses.repeats} of its {misses.checks} checks asked again for data that it already had.
          </li>
        </ul>
        <p>Both were counted after the test, to understand the misses.</p>
        <table className="versus">
          <thead><tr><th scope="col">Right reason for each failure</th><th scope="col">AI</th><th scope="col">Fixed rules</th></tr></thead>
          <tbody>
            {test.by_failure.map(one => (
              <Line key={one.truth.cause} name={plainCause(words, one.truth.cause, one.truth.service)} both={one}
                value={side => share(side.cause_right, side.runs)} />
            ))}
          </tbody>
        </table>
      </section>
      <section>
        <h2>Every run of the locked test</h2>
        <p>
          In the order in which they ran. None was repeated or left out. Attempts that ended before the AI started, and everything else that
          did not go as planned, are in the <a href={`${REPOSITORY}/blob/master/evals/final.md`}>full report</a>.
        </p>
        <table className="runs">
          <thead><tr><th scope="col">Run (UTC)</th><th scope="col">Really broken</th><th scope="col">The AI said</th><th scope="col">Its fix</th><th scope="col">The fixed rules said</th><th scope="col">Confidence of the AI</th></tr></thead>
          <tbody>{test.runs.map(run => <Row key={run.number} run={run} />)}</tbody>
        </table>
      </section>
    </>
  )
}

function Line({ name, both, value }: { name: string; both: SideBySide; value: (one: SideBySide['agent']) => string | number }) {
  return <tr><th scope="row">{name}</th><td>{value(both.agent)}</td><td>{value(both.rules)}</td></tr>
}

function Row({ run }: { run: LockedRun }) {
  const { truth, rules } = run
  return (
    <tr>
      <th scope="row">Run {run.number}<small>{day(run.at)}, {run.at.slice(11, 16)}</small></th>
      <td data-label="Really broken">{truth ? plainCause(words, truth.cause, truth.service) : 'Nothing.'}</td>
      <td data-label="The AI said">
        <Answer one={run} />
        {truth && !run.cause_right && <small>{run.opened_the_cause ? 'It opened data with signs of the reason.' : 'It never opened the data that shows the reason.'}</small>}
      </td>
      <td data-label="Its fix">{run.fix_right === null || run.fix === 'none' ? 'None' : <><Mark right={run.fix_right} /> {plainFix(words, run.fix!)}</>}</td>
      <td data-label="The fixed rules said"><Answer one={rules} /></td>
      <td data-label="Confidence of the AI">{run.cause ? run.confidence : 'None'}{run.seconds !== null && <small>after {Math.round(run.seconds)} s</small>}</td>
    </tr>
  )
}

function Answer({ one }: { one: LockedRun['rules'] }) {
  if (one.cause_right === null) return <b className="mark-open">{one.cause ? '? Not sure' : '? No answer'}</b>
  return <><Mark right={one.cause_right} /> {plainCause(words, one.cause!, one.service!)}</>
}
