import { Link } from 'react-router-dom'
import { useApi } from '../api/useApi'
import { Empty, ErrorState, Loading } from '../components/States'

export default function Projects() {
  const { data: projects, loading, error, reload } = useApi('/projects/')

  if (loading) return <Loading />
  if (error) return <ErrorState message={error} onRetry={reload} />

  return (
    <>
      <h1>Projects</h1>
      {projects.length === 0 ? (
        <Empty>No projects yet.</Empty>
      ) : (
        <div className="grid">
          {projects.map((project) => (
            <Link key={project.id} to={`/projects/${project.id}`} className="card card-link">
              <h2>{project.name}</h2>
              <div className="meta">
                <span>
                  {project.latest_version
                    ? `Latest version: v${project.latest_version}`
                    : 'No documents yet'}
                </span>
                {project.pending_changes > 0 && (
                  <span className="badge badge-pending">
                    {project.pending_changes} pending
                  </span>
                )}
              </div>
            </Link>
          ))}
        </div>
      )}
    </>
  )
}
