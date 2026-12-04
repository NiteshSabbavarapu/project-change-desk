import { Link } from 'react-router-dom'
import { useApi } from '../api/useApi'
import { Empty, ErrorState, Loading, formatDate } from '../components/States'

export default function Alerts() {
  const { data: alerts, loading, error, reload } = useApi('/alerts/')

  if (loading) return <Loading />
  if (error) return <ErrorState message={error} onRetry={reload} />

  return (
    <>
      <h1>Alerts</h1>
      {alerts.length === 0 ? (
        <Empty>No alerts yet. They appear here when a change is approved.</Empty>
      ) : (
        <div className="card list-card">
          {alerts.map((alert) => (
            <Link
              key={alert.id}
              to={`/changes?status=approved&focus=${alert.change}`}
              className="alert-row"
            >
              <span className="chip">{alert.department}</span>
              <span className="alert-message">{alert.message}</span>
              <span className="muted">{formatDate(alert.created_at)}</span>
            </Link>
          ))}
        </div>
      )}
    </>
  )
}
