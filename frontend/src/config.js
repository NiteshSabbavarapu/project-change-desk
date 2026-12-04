// The one place the backend address is defined.
// Local: http://localhost:8000. For deployment, set VITE_API_BASE_URL.
export const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'
).replace(/\/$/, '')
