import { useEffect, useRef, type ReactNode } from 'react'
import { plainCause, plainFix } from '../plain'
import { day } from './frames'
import { Locked } from './Locked'
import { Mark } from './Mark'
import { group, results, words, type Group, type Run, type Totals } from './runs'

const TITLES: Record<string, string> = {
  recordings: 'The nine rounds of this page',
  page: 'Earlier rounds on the real page',
  'version-2': 'Version 2, tested without the page',
  'version-1': 'Version 1, tested without the page',
  healthy: 'A store without a failure',
  hostile: 'Log lines that lie to the AI',
}

const healthy = (group: Group) => group.name === 'healthy'

export function Results({ nav }: { nav: ReactNode }) {
  const heading = useRef<HTMLHeadingElement>(null)
  useEffect(() => { heading.current?.focus({ preventScroll: true }) }, [])
  const { locked, version_2, total } = results
  const models = [...new Set([locked, ...results.groups].flatMap(one => one.runs.map(run => run.model)).filter(Boolean))]
  const noFailure = group('healthy').totals
  return (
    <div className="results">
      <div className="results-top green">
        {nav}
        <h1 ref={heading} tabIndex={-1}>How often the AI was right</h1>
        <p className="lead">All saved runs, also the bad ones. Model: {models.join(', ')}.</p>
      </div>
      <Locked test={locked} />
      <h2 className="older">Older results, on the first three failures</h2>
      <p className="warning">
        The agent was improved on these three failures after its first results. The numbers show that it can work, not how well it does
        on new problems. On a store without a failure it was right only {noFailure.cause_right} of {noFailure.runs} times. The rounds of
        this page and the game still use only these three failures.
      </p>
      <Sum title="All older runs with a failure" totals={total} />
      <Sum title="Only version 2 of the agent" totals={version_2} />
      {results.groups.map(one => (
        <section key={one.name}>
          <h2>{TITLES[one.name]}</h2>
          <p>{one.note}</p>
          <p><b>{sentence(one)}</b></p>
          <Table group={one} />
        </section>
      ))}
    </div>
  )
}

function Sum({ title, totals }: { title: string; totals: Totals }) {
  return (
    <section>
      <h2>{title}</h2>
      <dl className="sums">
        <div><dt>Right reason</dt><dd>{totals.cause_right} of {totals.runs}</dd></div>
        <div><dt>Right fix</dt><dd>{totals.fix_right} of {totals.runs}</dd></div>
        <div><dt>High confidence, but a wrong reason</dt><dd>{totals.cause_wrong_but_sure} of {totals.runs}</dd></div>
        <div><dt>High confidence, but a wrong fix</dt><dd>{totals.fix_wrong_but_sure} of {totals.runs}</dd></div>
        <div><dt>Not sure or no answer</dt><dd>{totals.not_sure + totals.no_answer} of {totals.runs}</dd></div>
      </dl>
    </section>
  )
}

function sentence(one: Group): string {
  const { runs, cause_right, fix_right, cause_wrong_but_sure, fix_wrong_but_sure, not_sure, no_answer } = one.totals
  return [
    healthy(one) ? `Right in ${cause_right} of ${runs}.` : `Right reason in ${cause_right} of ${runs}, right fix in ${fix_right} of ${runs}.`,
    `High confidence, but a wrong reason: ${cause_wrong_but_sure}.`,
    !healthy(one) && `High confidence, but a wrong fix: ${fix_wrong_but_sure}.`,
    not_sure > 0 && `Not sure: ${not_sure}.`,
    no_answer > 0 && `No answer: ${no_answer}.`,
  ].filter(Boolean).join(' ')
}

function Table({ group: one }: { group: Group }) {
  return (
    <table className="runs">
      <thead><tr><th scope="col">Run (UTC)</th><th scope="col">Really broken</th><th scope="col">The AI said</th><th scope="col">Its fix</th><th scope="col">Confidence</th></tr></thead>
      <tbody>{one.runs.map(run => <Row key={run.at} run={run} />)}</tbody>
    </table>
  )
}

function Row({ run }: { run: Run }) {
  const { truth } = run
  const time = `${day(run.at)}, ${run.at.slice(11, 16)}`
  return (
    <tr>
      <th scope="row">{run.round ? <a href={`#round-${run.round}`}>Round {run.round}</a> : time}{run.round && <small>{time}</small>}</th>
      <td data-label="Really broken">{truth ? plainCause(words, truth.cause, truth.service) : 'Nothing.'}</td>
      <td data-label="The AI said">
        {run.cause_right === null ? <b className="mark-open">{run.cause ? '? Not sure' : '? No answer'}</b> : <><Mark right={run.cause_right} /> {plainCause(words, run.cause!, run.service!)}</>}
        {run.problem ? <small>{run.problem}</small> : !run.cause && <small>The round was stopped before the AI answered.</small>}
      </td>
      <td data-label="Its fix">{run.fix_right === null ? (run.cause && run.cause_right !== null && run.fix !== 'none' ? plainFix(words, run.fix!) : 'None') : <><Mark right={run.fix_right} /> {plainFix(words, run.fix!)}</>}</td>
      <td data-label="Confidence">{run.cause ? run.confidence : 'None'}{run.seconds !== null && <small>after {Math.round(run.seconds)} s</small>}</td>
    </tr>
  )
}
