/**
 * Tests for formatters — currency, date, percentage, and hours formatting.
 *
 * Currency and date use Intl, which depends on the runtime ICU. Assertions below
 * normalize whitespace (pt-BR uses NBSP / NNBSP between "R$" and the number,
 * varying by Node version) to test behavior rather than exact bytes.
 */

import { describe, it, expect } from 'vitest'
import {
  formatCurrency,
  formatDate,
  formatDateTime,
  formatPercentage,
  formatHours,
} from 'src/shared/utils/formatters'

/** Replaces any Unicode space with a regular space. */
const norm = (s: string) => s.replace(/\s/g, ' ')

describe('formatCurrency', () => {
  it('formats number in Brazilian currency standard', () => {
    expect(norm(formatCurrency(2200))).toBe('R$ 2.200,00')
  })

  it('formats numeric string', () => {
    expect(norm(formatCurrency('2200.00'))).toBe('R$ 2.200,00')
  })

  it('always uses two decimal places', () => {
    expect(norm(formatCurrency(1))).toBe('R$ 1,00')
    expect(norm(formatCurrency(0.5))).toBe('R$ 0,50')
  })

  it('uses dot as thousands separator', () => {
    expect(norm(formatCurrency(1234567.89))).toBe('R$ 1.234.567,89')
  })

  it('formats negative values', () => {
    expect(norm(formatCurrency(-150.5))).toContain('150,50')
  })

  it('returns R$ 0,00 for non-numeric inputs', () => {
    expect(norm(formatCurrency('abc'))).toBe('R$ 0,00')
    expect(norm(formatCurrency(''))).toBe('R$ 0,00')
    expect(norm(formatCurrency(NaN))).toBe('R$ 0,00')
  })

  it('formats zero without falling back', () => {
    expect(norm(formatCurrency(0))).toBe('R$ 0,00')
  })
})

describe('formatDate', () => {
  it('formats ISO to DD/MM/YYYY', () => {
    expect(formatDate('2026-01-15T00:00:00')).toBe('15/01/2026')
  })

  it('returns "-" for empty string', () => {
    expect(formatDate('')).toBe('-')
  })

  it('does not throw on invalid date', () => {
    expect(() => formatDate('not-a-date')).not.toThrow()
  })
})

describe('formatDateTime', () => {
  it('includes time in output', () => {
    const out = formatDateTime('2026-01-15T14:30:00')
    expect(out).toContain('15/01/2026')
    expect(out).toContain('14:30')
  })

  it('returns "-" for empty string', () => {
    expect(formatDateTime('')).toBe('-')
  })
})

describe('formatPercentage', () => {
  it('formats with two decimals and % suffix', () => {
    expect(formatPercentage(12.5)).toBe('12.50%')
    expect(formatPercentage('40')).toBe('40.00%')
  })

  it('returns 0% for non-numeric input', () => {
    expect(formatPercentage('abc')).toBe('0%')
  })
})

describe('formatHours', () => {
  it('simple format appends "h" suffix', () => {
    expect(formatHours(8)).toBe('8h')
    expect(formatHours(8.5)).toBe('8.5h')
  })

  it('detailed format converts fraction to minutes', () => {
    expect(formatHours(8.5, true)).toBe('8h30min')
    expect(formatHours(1.25, true)).toBe('1h15min')
  })

  it('detailed format omits minutes when zero', () => {
    expect(formatHours(8, true)).toBe('8h')
  })

  it('rounds minutes in detailed format', () => {
    // 0.51h = 30.6min => 31min
    expect(formatHours(0.51, true)).toBe('0h31min')
  })

  it('returns 0h for non-numeric input', () => {
    expect(formatHours('abc')).toBe('0h')
  })
})
