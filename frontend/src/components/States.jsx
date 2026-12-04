// The three "nothing to show yet" states every screen needs.

export function Loading() {
  return <div className="page-state">Loading…</div>
}

export function ErrorState({ message, onRetry }) {
  return (
    <div className="page-state">
      <p className="error-text">{message}</p>
      {onRetry && (
        <button className="btn" onClick={onRetry}>
          Try again
        </button>
      )}
    </div>
  )
}

export function Empty({ children }) {
  return <div className="page-state muted">{children}</div>
}

export function formatDate(value) {
  return new Date(value).toLocaleString(undefined, {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}
