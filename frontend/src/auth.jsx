import { createContext, useContext, useEffect, useState } from 'react'
import { Navigate } from 'react-router-dom'
import client from './api/client'

const AuthContext = createContext(null)

// Where each role starts after login.
export function homePathFor(user) {
  if (user.role === 'designer') return '/projects'
  if (user.role === 'reviewer') return '/changes?status=pending'
  return '/changes'
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [checking, setChecking] = useState(true)

  // On page load: if we have a token, ask the server who we are.
  useEffect(() => {
    if (!localStorage.getItem('token')) {
      setChecking(false)
      return
    }
    client
      .get('/auth/me/')
      .then((response) => setUser(response.data))
      .catch(() => localStorage.removeItem('token'))
      .finally(() => setChecking(false))
  }, [])

  // The organisation's brand colour drives the whole UI through one CSS variable.
  useEffect(() => {
    const color = user?.organisation?.brand_color
    if (color) document.documentElement.style.setProperty('--brand', color)
    else document.documentElement.style.removeProperty('--brand')
  }, [user])

  async function login(username, password) {
    const response = await client.post('/auth/login/', { username, password })
    localStorage.setItem('token', response.data.token)
    setUser(response.data.user)
    return response.data.user
  }

  async function logout() {
    try {
      await client.post('/auth/logout/')
    } catch {
      // Even if the server call fails, we still log out locally.
    }
    localStorage.removeItem('token')
    setUser(null)
  }

  return (
    <AuthContext.Provider value={{ user, checking, login, logout }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  return useContext(AuthContext)
}

// Wrap a page with this to make it "logged-in users only".
export function RequireAuth({ children }) {
  const { user, checking } = useAuth()
  if (checking) return <div className="page-state">Loading…</div>
  if (!user) return <Navigate to="/login" replace />
  return children
}
