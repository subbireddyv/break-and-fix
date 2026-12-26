import { useEffect, useState, type ReactNode } from 'react'
import { RecordedBar } from './RecordedBar'
import { Replay } from './Replay'
import { Results } from './Results'
import { StartPage } from './StartPage'
import { completeRounds, group } from './runs'
import type { Recording } from './frames'

export const REPOSITORY = 'https://github.com/subbireddyv/break-and-fix'
const RUN_IT = `${REPOSITORY}#run-it`

function useHash(): string {
  const [hash, setHash] = useState(window.location.hash)
  useEffect(() => {
    const update = () => setHash(window.location.hash)
    window.addEventListener('hashchange', update)
    return () => window.removeEventListener('hashchange', update)
  }, [])
  return hash
}

/** A round without a full replay can still be opened from the list. Only the choice at random leaves it out. */
function openAnotherRound(current?: number) {
  const complete = completeRounds.filter(run => run.round !== current)
  window.location.hash = `#round-${complete[Math.floor(Math.random() * complete.length)]!.round}`
}

export function PublicPage() {
  const hash = useHash()
  const number = Number(/^#round-(\d+)$/.exec(hash)?.[1])
  const isRound = group('recordings').runs.some(run => run.round === number)
  useEffect(() => { window.scrollTo(0, 0) }, [hash])
  const nav = (
    <header className="nav">
      <b>Break and Fix</b>
      <span>{hash !== '' && <a href="#">Start page</a>}{hash !== '#results' && <a href="#results">Results</a>}<a href={REPOSITORY}>Code</a></span>
    </header>
  )
  return (
    <div className="page">
      {isRound ? <main><Round key={number} number={number} nav={nav} /></main> : (
        <>
          <RecordedBar text="This page replays rounds that really happened. Nothing here is live." />
          <main>{hash === '#results' ? <Results nav={nav} /> : <StartPage nav={nav} onWatch={() => openAnotherRound()} />}</main>
        </>
      )}
      <footer>
        <p>
          In the version that you run yourself, the store and the AI are live. You also get a game there: find the failure before the AI does.{' '}
          <a href={RUN_IT}>How to run it</a>
        </p>
        <p>The orders and customers are made up. The failures are real.</p>
      </footer>
    </div>
  )
}

function Round({ number, nav }: { number: number; nav: ReactNode }) {
  const [recording, setRecording] = useState<Recording | null>(null)
  const [failed, setFailed] = useState(false)
  useEffect(() => {
    const stop = new AbortController()
    fetch(`${import.meta.env.BASE_URL}rounds/${number}.json`, { signal: stop.signal })
      .then(response => (response.ok ? response.json() : Promise.reject(new Error(String(response.status)))))
      .then(setRecording, () => { if (!stop.signal.aborted) setFailed(true) })
    return () => stop.abort()
  }, [number])
  if (recording?.frames.length) return <Replay recording={recording} nav={nav} onAnother={() => openAnotherRound(number)} />
  const title = recording ? `Round ${number} has no replay.` : failed ? 'The recording could not be loaded.' : 'Loading the recording...'
  return (
    <>
      <RecordedBar text={`Round ${number}. Nothing here is live.`} />
      <div className="story yellow"><div className="sky">{nav}<div className="head"><h1>{title}</h1><p role="status">{recording?.problem ?? (failed && 'Check the connection and open the page again.')}</p>{recording && <p><a href="#results">See its result</a></p>}</div></div></div>
    </>
  )
}
