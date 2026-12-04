import { useCallback, useEffect, useState } from 'react'
import client, { errorMessage } from './client'

// Small helper for "load this URL and show it".
// Gives back the data, a loading flag, an error message and a reload function.
export function useApi(url) {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const reload = useCallback(async () => {
    if (!url) return
    setLoading(true)
    setError('')
    try {
      const response = await client.get(url)
      setData(response.data)
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setLoading(false)
    }
  }, [url])

  useEffect(() => {
    reload()
  }, [reload])

  return { data, loading, error, reload }
}
