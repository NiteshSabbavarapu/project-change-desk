import { useState } from 'react'
import client, { errorMessage } from '../api/client'
import { useAuth } from '../auth'
import { formatDate } from './States'

export default function ChangeCard({ change, highlighted, onDecided }) {
  const { user } = useAuth()
  const [showEvidence, setShowEvidence] = useState(false)
  const [comment, setComment] = useState('')
  const [busy, setBusy] = useState('')
  const [error, setError] = useState('')

  const canDecide = user.role === 'reviewer' && change.status === 'pending'
  const commentNeededToApprove = user.organisation?.require_comment_on_approve

  async function decide(action) {
    const needsComment = action === 'reject' || commentNeededToApprove
    if (needsComment && !comment.trim()) {
      setError(
        action === 'reject'
          ? 'Add a comment explaining the rejection.'
          : 'Your organisation requires a comment to approve.',
      )
      return
    }
    setError('')
    setBusy(action)
    try {
      await client.post(`/changes/${change.id}/${action}/`, { comment: comment.trim() })
      onDecided()
    } catch (err) {
      setError(errorMessage(err))
      setBusy('')
    }
  }

  return (
    <article
      id={`change-${change.id}`}
      className={`card change${highlighted ? ' change-highlight' : ''}`}
    >
      <div className="card-head">
        <h2>{change.field_name}</h2>
        <span className="muted">
          {change.project_name} · v{change.from_version} → v{change.to_version}
        </span>
      </div>

      <div className="diff">
        <span className="old">{change.old_value || '(none)'}</span>
        <span className="arrow">→</span>
        <span className="new">{change.new_value || '(none)'}</span>
        {change.confidence === 'uncertain' && (
          <span
            className="badge badge-uncertain"
            title="The AI inferred this, or its evidence did not match the documents. Check carefully."
          >
            Uncertain
          </span>
        )}
        {change.status !== 'pending' && (
          <span className={`badge badge-${change.status}`}>{change.status}</span>
        )}
      </div>

      <dl className="facts">
        <dt>Affects</dt>
        <dd>
          {change.affected_departments.length === 0 && <span className="muted">No department</span>}
          {change.affected_departments.map((department) => (
            <span key={department} className="chip">{department}</span>
          ))}
        </dd>
        {change.suggested_action && (
          <>
            <dt>Suggested</dt>
            <dd>{change.suggested_action}</dd>
          </>
        )}
      </dl>

      <button className="link-button" onClick={() => setShowEvidence(!showEvidence)}>
        {showEvidence ? '▾ Hide evidence' : '▸ Show evidence'}
      </button>
      {showEvidence && (
        <div className="evidence">
          <div>
            <div className="evidence-label">v{change.from_version} (old)</div>
            <blockquote>{change.evidence_old || 'No evidence given.'}</blockquote>
          </div>
          <div>
            <div className="evidence-label">v{change.to_version} (new)</div>
            <blockquote>{change.evidence_new || 'No evidence given.'}</blockquote>
          </div>
        </div>
      )}

      {change.decisions.map((decision) => (
        <div key={decision.id} className="decision">
          <strong>{decision.reviewer}</strong> {decision.decision} this on{' '}
          {formatDate(decision.decided_at)}
          {decision.comment && <div className="decision-comment">“{decision.comment}”</div>}
        </div>
      ))}

      {canDecide && (
        <div className="decide">
          <input
            aria-label="Comment"
            placeholder={
              commentNeededToApprove ? 'Comment (required)' : 'Comment (required to reject)'
            }
            value={comment}
            onChange={(e) => setComment(e.target.value)}
            maxLength={2000}
            disabled={!!busy}
          />
          <button className="btn btn-danger" onClick={() => decide('reject')} disabled={!!busy}>
            {busy === 'reject' ? 'Rejecting…' : 'Reject'}
          </button>
          <button className="btn btn-primary" onClick={() => decide('approve')} disabled={!!busy}>
            {busy === 'approve' ? 'Approving…' : 'Approve'}
          </button>
        </div>
      )}
      {error && <p className="error-text" role="alert">{error}</p>}
    </article>
  )
}
