export function Mark({ right }: { right: boolean }) {
  return right ? <b className="mark-right">✓ Right</b> : <b className="mark-wrong">✗ Wrong</b>
}
