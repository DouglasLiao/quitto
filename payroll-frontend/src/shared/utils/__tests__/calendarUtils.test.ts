/**
 * Tests for calendarUtils
 *
 * Validates that getMonthCalendarInfo accurately computes workdays,
 * Sundays, and holidays across different months.
 */

import { describe, it, expect } from 'vitest'
import { getMonthCalendarInfo } from 'src/shared/utils/calendarUtils'

describe('calendarUtils', () => {
  describe('getMonthCalendarInfo', () => {
    it('should calculate calendar info for January 2026', () => {
      const result = getMonthCalendarInfo('01/2026')

      expect(result.workDays).toBeGreaterThan(20)
      expect(result.restDays).toBeGreaterThan(4)
      expect(result.totalDays).toBe(31)
      expect(result.workDays + result.restDays).toBeLessThanOrEqual(31)
    })

    it('should calculate calendar info for February 2026 (non-leap year)', () => {
      const result = getMonthCalendarInfo('02/2026')

      expect(result.totalDays).toBe(28)
      expect(result.workDays).toBeGreaterThan(18)
      expect(result.workDays).toBeLessThan(25)
    })

    it('should include Brazilian holidays in calculation', () => {
      // January has 1 holiday (New Year's Day - 01/01)
      const jan = getMonthCalendarInfo('01/2026')

      // December has Christmas holiday (25/12)
      const dec = getMonthCalendarInfo('12/2025')

      expect(jan.holidays).toBeGreaterThanOrEqual(1)
      expect(dec.holidays).toBeGreaterThanOrEqual(1)
    })

    it('should calculate restDays correctly (sundays + holidays)', () => {
      const result = getMonthCalendarInfo('01/2026')

      // restDays should be the sum of Sundays + holidays
      expect(result.restDays).toBe(result.sundays + result.holidays)
    })

    it('should handle different months with varying business days', () => {
      const jan = getMonthCalendarInfo('01/2026')
      const feb = getMonthCalendarInfo('02/2026')

      // January (31 days) should have more workdays than February (28 days)
      expect(jan.workDays).toBeGreaterThan(feb.workDays)
    })
  })
})
