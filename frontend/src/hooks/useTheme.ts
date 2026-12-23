import { useCallback, useSyncExternalStore } from 'react'
import { THEME_EVENT, currentTheme, setTheme } from '../lib/theme'
import type { Theme } from '../lib/theme'

function subscribe(onChange: () => void): () => void {
  window.addEventListener(THEME_EVENT, onChange)
  return () => window.removeEventListener(THEME_EVENT, onChange)
}

export function useTheme(): { theme: Theme; toggle: () => void } {
  const theme = useSyncExternalStore(subscribe, currentTheme, () => 'light' as Theme)
  const toggle = useCallback(() => {
    setTheme(currentTheme() === 'dark' ? 'light' : 'dark')
  }, [])
  return { theme, toggle }
}
