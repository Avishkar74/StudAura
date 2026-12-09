/// <reference types="node" />
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { readFileSync } from 'node:fs'
import { afterEach, describe, expect, it } from 'vitest'
import { ThemeToggle } from './ThemeToggle'

afterEach(() => {
  delete document.documentElement.dataset.theme
  localStorage.clear()
})

describe('ThemeToggle', () => {
  it('switches the page theme both ways and remembers the choice', async () => {
    const user = userEvent.setup()
    render(<ThemeToggle />)
    await user.click(screen.getByRole('button', { name: 'Switch to light theme' }))
    expect(document.documentElement.dataset.theme).toBe('light')
    expect(localStorage.getItem('studaura.theme')).toBe('light')
    await user.click(screen.getByRole('button', { name: 'Switch to dark theme' }))
    expect(document.documentElement.dataset.theme).toBe('dark')
    expect(localStorage.getItem('studaura.theme')).toBe('dark')
  })

  it('starts from the theme already applied to the page', () => {
    document.documentElement.dataset.theme = 'light'
    render(<ThemeToggle />)
    expect(screen.getByRole('button', { name: 'Switch to dark theme' })).toBeInTheDocument()
  })
})

// --- Both palettes must stay readable (WCAG AA). --------------------------------------------

const css = readFileSync('src/styles/tokens.css', 'utf8')

function palette(selector: string): Record<string, string> {
  const start = css.indexOf(`${selector} {`)
  const block = css.slice(start, css.indexOf('}', start))
  return Object.fromEntries(
    [...block.matchAll(/--([\w-]+): (#[0-9a-f]{6});/g)].map((m) => [m[1], m[2]]),
  )
}

function luminance(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const c = parseInt(hex.slice(i, i + 2), 16) / 255
    return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4
  })
  return 0.2126 * r + 0.7152 * g + 0.0722 * b
}

function contrast(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x)
  return (hi + 0.05) / (lo + 0.05)
}

const SURFACES = ['bg', 'surface-1', 'surface-2']
const TEXT = ['text-primary', 'text-secondary', 'text-muted']
const TONES = ['accent', 'success', 'warning', 'revision', 'info']

/** [foreground, background, minimum ratio] */
const PAIRS: [string, string, number][] = [
  ...[...TEXT, ...TONES].flatMap((fg) =>
    SURFACES.map((bg) => [fg, bg, 4.5] as [string, string, number]),
  ),
  ...TEXT.map((fg) => [fg, 'surface-3', 4.5] as [string, string, number]),
  ['text-primary', 'accent-soft', 4.5],
  ['text-muted', 'accent-soft', 4.5],
  ['on-accent', 'accent', 4.5],
  ['on-accent', 'accent-hover', 4.5],
  ['accent', 'surface-3', 3], // progress fill on its track
  ...SURFACES.map((bg) => ['border-strong', bg, 3] as [string, string, number]),
  ...SURFACES.map((bg) => ['focus', bg, 3] as [string, string, number]),
]

describe.each([
  ['dark', ':root'],
  ['light', ":root[data-theme='light']"],
])('%s palette contrast', (_name, selector) => {
  const colors = palette(selector)

  it.each(PAIRS)('%s on %s is at least %s:1', (fg, bg, minimum) => {
    expect(contrast(colors[fg], colors[bg])).toBeGreaterThanOrEqual(minimum)
  })
})
