import { useEffect } from 'react'
import { useSearchParams } from 'react-router-dom'
import { useApi } from '../api/useApi'
import { useAuth } from '../auth'
import ChangeCard from '../components/ChangeCard'
import { Empty, ErrorState, Loading } from '../components/States'

// To add a new status filter, add one line here (and the status on the server).
const TABS = [
  { value: 'pending', label: 'Pending' },
  { value: 'approved', label: 'Approved' },
  { value: 'rejected', label: 'Rejected' },
]

export default function Changes() {
  const { user } = useAuth()
  const [params, setParams] = useSearchParams()

  // Marketing and Sales only ever get approved changes (the server enforces it too).
  const approvedOnly = user.role === 'marketing' || user.role === 'sales'
  const requested = params.get('status')
  const status = approvedOnly
    ? 'approved'
    : TABS.some((tab) => tab.value === requested)
      ? requested
      : 'pending'
  const project = params.get('project')
  const focusId = Number(params.get('focus'))

  const url = `/changes/?status=${status}${project ? `&project=${project}` : ''}`
  const { data: changes, loading, error, reload } = useApi(url)

  // When arriving from an alert, scroll to that change.
  useEffect(() => {
    if (focusId && changes) {
      document.getElementById(`change-${focusId}`)?.scrollIntoView({ block: 'center' })
    }
  }, [focusId, changes])

  function selectTab(value) {
    const next = { status: value }
    if (project) next.project = project
    setParams(next)
  }

  return (
    <>
      <h1>{approvedOnly ? 'Approved changes' : 'Changes'}</h1>

      {!approvedOnly && (
        <div className="tabs" role="tablist">
          {TABS.map((tab) => (
            <button
              key={tab.value}
              role="tab"
              aria-selected={status === tab.value}
              className={status === tab.value ? 'tab tab-active' : 'tab'}
              onClick={() => selectTab(tab.value)}
            >
              {tab.label}
            </button>
          ))}
        </div>
      )}

      {project && (
        <p className="muted filter-note">
          Showing one project only.{' '}
          <button className="link-button" onClick={() => setParams({ status })}>
            Show all projects
          </button>
        </p>
      )}

      {loading && <Loading />}
      {!loading && error && <ErrorState message={error} onRetry={reload} />}
      {!loading && !error && changes.length === 0 && <Empty>No {status} changes.</Empty>}
      {!loading &&
        !error &&
        changes.map((change) => (
          <ChangeCard
            key={change.id}
            change={change}
            highlighted={change.id === focusId}
            onDecided={reload}
          />
        ))}
    </>
  )
}
