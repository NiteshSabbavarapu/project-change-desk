import axios from 'axios'
import { API_BASE_URL } from '../config'

// Every API call in the app goes through this client.
const client = axios.create({ baseURL: `${API_BASE_URL}/api` })

// Attach the login token (if we have one) to every request.
client.interceptors.request.use((config) => {
  const token = localStorage.getItem('token')
  if (token) config.headers.Authorization = `Token ${token}`
  return config
})

// If the server says our login is no longer valid, go back to Login.
client.interceptors.response.use(
  (response) => response,
  (error) => {
    const isLoginCall = error.config?.url?.includes('/auth/login/')
    if (error.response?.status === 401 && !isLoginCall) {
      localStorage.removeItem('token')
      if (window.location.pathname !== '/login') window.location.assign('/login')
    }
    return Promise.reject(error)
  },
)

// Turn any API error into one short sentence a user can read.
export function errorMessage(error) {
  if (!error.response) return 'Cannot reach the server. Check your connection and try again.'
  if (error.response.status === 429) return 'Too many attempts. Please wait a minute and try again.'
  if (error.response.status === 404) return 'This was not found, or you do not have access to it.'
  return error.response.data?.detail || 'Something went wrong. Please try again.'
}

export default client
