import { useCallback, useEffect, useState } from 'react'
import { api } from '../lib/api'
import { getErrorMessage } from '../lib/errors'

interface FetchState<T> {
  data: T | null
  error: string | null
  loading: boolean
}

export function useFetch<T>(url: string) {
  const [state, setState] = useState<FetchState<T>>({
    data: null,
    error: null,
    loading: true,
  })
  const [version, setVersion] = useState(0)

  useEffect(() => {
    let active = true
    api
      .get<T>(url)
      .then((response) => {
        if (active) setState({ data: response.data, error: null, loading: false })
      })
      .catch((error: unknown) => {
        if (active) {
          setState({ data: null, error: getErrorMessage(error), loading: false })
        }
      })
    return () => {
      active = false
    }
  }, [url, version])

  const reload = useCallback(() => {
    setState((previous) => ({ ...previous, loading: true }))
    setVersion((value) => value + 1)
  }, [])

  const setData = useCallback((data: T) => {
    setState({ data, error: null, loading: false })
  }, [])

  return { ...state, reload, setData }
}
