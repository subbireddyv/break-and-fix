import type { ReactNode } from 'react'

/** Stays on the screen on every page, so that nobody takes a recording for something live. */
export function RecordedBar({ text, children }: { text: string; children?: ReactNode }) {
  return <div className="banner recorded-bar"><p><b className="recorded-tag">Recorded</b> {text}</p>{children && <div>{children}</div>}</div>
}
