// The one place the backend address is defined.
//   Local:      VITE_API_BASE_URL=http://localhost:8000
//   Production: VITE_API_BASE_URL=https://<the Render address>
// (An empty value means "same address as this website".)
export const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000'
).replace(/\/$/, '')
