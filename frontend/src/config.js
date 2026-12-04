// The one place the backend address is defined.
//   Local:      VITE_API_BASE_URL=http://localhost:8000
//   Production: VITE_API_BASE_URL=   (empty = same address as the website,
//               because nginx serves the site and forwards /api to Django)
export const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000'
).replace(/\/$/, '')
