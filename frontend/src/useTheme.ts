import { useState, useSyncExternalStore } from 'react'

export type Theme = 'light' | 'dark'

// The same key is read by the script in index.html.
const STORAGE_KEY = 'theme'

const systemDark = window.matchMedia('(prefers-color-scheme: dark)')

/** The current theme: chosen by the user, otherwise the system one. */
export function useTheme(): { theme: Theme; toggle: () => void } {
  const [chosen, setChosen] = useState(readChosen)
  // Renders again when the system theme changes, e.g. in the evening.
  const system = useSyncExternalStore(subscribeToSystem, getSystemTheme)
  const theme = chosen ?? system

  function toggle() {
    const next: Theme = theme === 'dark' ? 'light' : 'dark'
    // Choosing the system theme again means following the system.
    const stored = next === system ? null : next
    if (stored === null) localStorage.removeItem(STORAGE_KEY)
    else localStorage.setItem(STORAGE_KEY, stored)
    // All colors are light-dark() values, so this switches every one; an
    // empty value returns to `light dark` from index.css.
    document.documentElement.style.colorScheme = stored ?? ''
    setChosen(stored)
  }

  return { theme, toggle }
}

function readChosen(): Theme | null {
  const value = localStorage.getItem(STORAGE_KEY)
  return value === 'light' || value === 'dark' ? value : null
}

function getSystemTheme(): Theme {
  return systemDark.matches ? 'dark' : 'light'
}

function subscribeToSystem(onChange: () => void) {
  systemDark.addEventListener('change', onChange)
  return () => systemDark.removeEventListener('change', onChange)
}
