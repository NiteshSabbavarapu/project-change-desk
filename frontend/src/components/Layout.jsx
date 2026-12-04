import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import { useAuth } from '../auth'

export default function Layout() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()

  async function handleLogout() {
    await logout()
    navigate('/login')
  }

  return (
    <>
      <header className="topbar">
        <div className="topbar-inner">
          <div className="org">
            <span className="org-dot" />
            {user.organisation?.name}
          </div>
          <nav className="nav">
            <NavLink to="/projects">Projects</NavLink>
            <NavLink to="/changes">Changes</NavLink>
            <NavLink to="/alerts">Alerts</NavLink>
          </nav>
          <div className="who">
            <span className="who-name">{user.username}</span>
            <span className="badge badge-role">{user.role}</span>
            <button className="btn btn-ghost" onClick={handleLogout}>
              Log out
            </button>
          </div>
        </div>
      </header>
      <main className="container">
        <Outlet />
      </main>
    </>
  )
}
