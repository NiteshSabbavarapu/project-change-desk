import { useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import client, { errorMessage } from '../api/client'
import { useApi } from '../api/useApi'
import { useAuth } from '../auth'
import { Empty, ErrorState, Loading, formatDate } from '../components/States'

export default function ProjectDetail() {
  const { projectId } = useParams()
  const { user } = useAuth()
  const isDesigner = user.role === 'designer'

  const project = useApi(`/projects/${projectId}/`)
  const versions = useApi(`/projects/${projectId}/versions/`)
  const comparisons = useApi(`/projects/${projectId}/comparisons/`)

  const fileInput = useRef(null)
  const [uploading, setUploading] = useState(false)
  const [uploadError, setUploadError] = useState('')
  const [notice, setNotice] = useState('')
  const [retryingId, setRetryingId] = useState(null)
  const [openVersion, setOpenVersion] = useState(null) // the version being read

  function reloadAll() {
    project.reload()
    versions.reload()
    comparisons.reload()
  }

  async function handleUpload(event) {
    event.preventDefault()
    const file = fileInput.current.files[0]
    if (!file) {
      setUploadError('Choose a .txt or .pdf file first.')
      return
    }
    setUploadError('')
    setNotice('')
    setUploading(true)
    try {
      const body = new FormData()
      body.append('file', file)
      const { data } = await client.post(`/projects/${projectId}/versions/`, body)
      const number = data.version.version_number
      if (!data.comparison) {
        setNotice(`Version ${number} saved. Upload the next version to compare.`)
      } else if (data.comparison.status === 'completed') {
        setNotice(
          `Version ${number} saved. ${data.comparison.changes_count} change(s) sent for review.`,
        )
      } else {
        setNotice(`Version ${number} saved, but the AI comparison failed. You can retry below.`)
      }
      fileInput.current.value = ''
      reloadAll()
    } catch (err) {
      setUploadError(errorMessage(err))
    } finally {
      setUploading(false)
    }
  }

  async function handleRetry(comparisonId) {
    setRetryingId(comparisonId)
    setNotice('')
    try {
      await client.post(`/comparisons/${comparisonId}/retry/`)
    } catch (err) {
      setUploadError(errorMessage(err))
    } finally {
      setRetryingId(null)
      reloadAll()
    }
  }

  async function handleOpenVersion(versionId) {
    try {
      const { data } = await client.get(`/versions/${versionId}/`)
      setOpenVersion(data)
    } catch (err) {
      setUploadError(errorMessage(err))
    }
  }

  if (project.loading || versions.loading || comparisons.loading) return <Loading />
  const error = project.error || versions.error || comparisons.error
  if (error) return <ErrorState message={error} onRetry={reloadAll} />

  // Look up the AI run that belongs to each version number.
  const comparisonFor = {}
  comparisons.data.forEach((c) => (comparisonFor[c.to_version] = c))

  return (
    <>
      <Link to="/projects" className="back-link">← Projects</Link>
      <h1>{project.data.name}</h1>

      {isDesigner && (
        <form className="card upload" onSubmit={handleUpload}>
          <div>
            <h2>Upload a new version</h2>
            <p className="muted">
              Text file or text-based PDF, up to 2 MB. Earlier versions are kept.
            </p>
          </div>
          <div className="upload-row">
            <input ref={fileInput} type="file" accept=".txt,.pdf" disabled={uploading} />
            <button className="btn btn-primary" disabled={uploading}>
              {uploading ? 'Uploading and comparing…' : 'Upload'}
            </button>
          </div>
          {uploadError && <p className="error-text" role="alert">{uploadError}</p>}
          {notice && <p className="notice">{notice}</p>}
        </form>
      )}

      <h2 className="section-title">Version history</h2>
      {versions.data.length === 0 ? (
        <Empty>No documents uploaded yet.</Empty>
      ) : (
        <div className="card table-card">
          <table>
            <thead>
              <tr>
                <th>Version</th>
                <th>File</th>
                <th>Uploaded by</th>
                <th>When</th>
                <th>AI comparison</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {versions.data.map((version) => {
                const comparison = comparisonFor[version.version_number]
                return (
                  <tr key={version.id}>
                    <td><strong>v{version.version_number}</strong></td>
                    <td>{version.filename}</td>
                    <td>{version.uploaded_by}</td>
                    <td>{formatDate(version.uploaded_at)}</td>
                    <td>
                      {!comparison && <span className="muted">First version</span>}
                      {comparison?.status === 'completed' && (
                        <Link to={`/changes?status=pending&project=${projectId}`}>
                          {comparison.changes_count} change(s) vs v{comparison.from_version}
                        </Link>
                      )}
                      {comparison && comparison.status !== 'completed' && (
                        <div className="failed">
                          <span className="badge badge-rejected">
                            {comparison.status === 'failed' ? 'Failed' : 'Not finished'}
                          </span>
                          <span className="muted">{comparison.error_message}</span>
                          {isDesigner && (
                            <button
                              className="btn btn-small"
                              onClick={() => handleRetry(comparison.id)}
                              disabled={retryingId === comparison.id}
                            >
                              {retryingId === comparison.id ? 'Retrying…' : 'Retry'}
                            </button>
                          )}
                        </div>
                      )}
                    </td>
                    <td className="right">
                      <button
                        className="btn btn-small"
                        onClick={() => handleOpenVersion(version.id)}
                      >
                        View text
                      </button>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}

      {openVersion && (
        <div className="card">
          <div className="card-head">
            <h2>
              v{openVersion.version_number} · {openVersion.filename}
            </h2>
            <button className="btn btn-small" onClick={() => setOpenVersion(null)}>
              Close
            </button>
          </div>
          <pre className="doc-text">{openVersion.content}</pre>
        </div>
      )}
    </>
  )
}
