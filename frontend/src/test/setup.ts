import '@testing-library/jest-dom/vitest'
import { cleanup } from '@testing-library/react'
import { afterEach } from 'vitest'

afterEach(() => {
  cleanup()
  localStorage.clear()
  document.documentElement.classList.remove('dark')
})

/** Stubs window.matchMedia so a test can choose whether the system prefers dark mode. */
export function stubSystemTheme(prefersDark: boolean): void {
  const stub = (query: string) =>
    ({ matches: prefersDark, media: query, addEventListener() {}, removeEventListener() {} }) as unknown as MediaQueryList
  Object.defineProperty(window, 'matchMedia', { writable: true, configurable: true, value: stub })
}
