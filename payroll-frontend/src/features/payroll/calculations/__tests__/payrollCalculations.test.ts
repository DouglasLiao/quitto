/**
 * Tests for payrollCalculations — the financial core of the frontend.
 *
 * This function calculates the payable amount shown in the live preview of
 * PayrollFormDialog. The backend has its own implementation at
 * `/payrolls/calculate/`; these tests lock down client-side behavior so any
 * future divergence surfaces as a failure rather than a wrong number on screen.
 *
 * Tests observable behavior (returned values), not implementation details.
 */

import { describe, it, expect } from 'vitest'
import { calculatePayroll } from 'src/features/payroll/calculations/payrollCalculations'
import type { Provider } from 'src/shared/types'
import type { PayrollFormInputs } from 'src/shared/components/dialogs/PayrollFormDialog'

/** Base provider: R$ 2,200.00 / 220h => R$ 10.00 per hour. */
const makeProvider = (overrides: Partial<Provider> = {}): Provider => ({
  id: 1,
  name: 'Test Provider',
  role: 'Developer',
  monthly_value: '2200.00',
  monthly_hours: 220,
  advance_enabled: false,
  advance_percentage: '0',
  vt_enabled: false,
  vt_fare: '0',
  vt_trips_per_day: 0,
  vt_value: '0',
  payment_method: 'PIX',
  ...overrides,
})

const makeForm = (
  overrides: Partial<PayrollFormInputs> = {}
): PayrollFormInputs =>
  ({
    provider_id: 1,
    reference_month: '01/2026',
    overtime_hours_50: 0,
    holiday_hours: 0,
    night_hours: 0,
    late_minutes: 0,
    absence_days: 0,
    manual_discounts: 0,
    ...overrides,
  }) as PayrollFormInputs

/** January/2026: 21 workdays, 10 rest days (values from calendarUtils). */
const calendar = { workDays: 21, restDays: 10 }

describe('calculatePayroll', () => {
  describe('hourly rate', () => {
    it('derives hourly rate from monthly_value / monthly_hours', () => {
      const r = calculatePayroll(makeProvider(), makeForm(), calendar)
      expect(r.hourlyRate).toBe(10)
    })

    it('applies statutory multipliers over hourly rate', () => {
      const r = calculatePayroll(makeProvider(), makeForm(), calendar)

      expect(r.overtimeValue).toBe(15) // 50% overtime => 1.5x
      expect(r.holidayValue).toBe(20) // holiday => 2x
      expect(r.nightValue).toBe(12) // night shift => 1.2x
    })
  })

  describe('no entries', () => {
    it('pays exact monthly value when there are no additionals or discounts', () => {
      const r = calculatePayroll(makeProvider(), makeForm(), calendar)

      expect(r.totalAdditionals).toBe(0)
      expect(r.totalDiscounts).toBe(0)
      expect(r.finalValue).toBe(2200)
    })

    it('returns all zeros when no provider is selected', () => {
      const r = calculatePayroll(null, makeForm(), calendar)

      expect(r.hourlyRate).toBe(0)
      expect(r.finalValue).toBe(0)
      expect(r.advanceValue).toBe(0)
      expect(r.calculatedVT).toBe(0)
    })
  })

  describe('additionals', () => {
    it('calculates overtime at 1.5x', () => {
      const r = calculatePayroll(
        makeProvider(),
        makeForm({ overtime_hours_50: 10 }),
        calendar
      )
      expect(r.totalOvertime).toBe(150) // 10h x R$ 15
    })

    it('calculates holiday hours at 2x', () => {
      const r = calculatePayroll(
        makeProvider(),
        makeForm({ holiday_hours: 5 }),
        calendar
      )
      expect(r.totalHoliday).toBe(100) // 5h x R$ 20
    })

    it('calculates night shift at 1.2x and does NOT include it in DSR', () => {
      const r = calculatePayroll(
        makeProvider(),
        makeForm({ night_hours: 10 }),
        calendar
      )

      expect(r.totalNight).toBe(120) // 10h x R$ 12
      // DSR applies only to overtime + holiday, so it stays zero here.
      expect(r.dsrValue).toBe(0)
    })

    it('calculates DSR as (overtime + holiday) / workDays * restDays', () => {
      const r = calculatePayroll(
        makeProvider(),
        makeForm({ overtime_hours_50: 10, holiday_hours: 5 }),
        calendar
      )

      // (150 + 100) / 21 x 10
      expect(r.dsrValue).toBeCloseTo((250 / 21) * 10, 10)
    })

    it('sums overtime, holiday, night shift, and DSR into totalAdditionals', () => {
      const r = calculatePayroll(
        makeProvider(),
        makeForm({ overtime_hours_50: 10, holiday_hours: 5, night_hours: 10 }),
        calendar
      )

      expect(r.totalAdditionals).toBeCloseTo(
        150 + 100 + 120 + (250 / 21) * 10,
        10
      )
    })
  })

  describe('discounts', () => {
    it('converts late minutes to hours against hourly rate', () => {
      const r = calculatePayroll(
        makeProvider(),
        makeForm({ late_minutes: 90 }),
        calendar
      )
      expect(r.lateDiscount).toBe(15) // 90min = 1.5h x R$ 10
    })

    it('calculates absence as monthly value / 30 per day', () => {
      const r = calculatePayroll(
        makeProvider(),
        makeForm({ absence_days: 3 }),
        calendar
      )

      // 30-day rule (not workdays): 2200 / 30 x 3
      expect(r.absenceDiscount).toBeCloseTo((2200 / 30) * 3, 10)
    })

    it('sums late, absence, and manual discounts into totalDiscounts', () => {
      const r = calculatePayroll(
        makeProvider(),
        makeForm({ late_minutes: 60, absence_days: 1, manual_discounts: 50 }),
        calendar
      )

      expect(r.totalDiscounts).toBeCloseTo(10 + 2200 / 30 + 50, 10)
    })
  })

  describe('transport voucher', () => {
    it('does not calculate VT when vt_enabled is false', () => {
      const r = calculatePayroll(
        makeProvider({
          vt_enabled: false,
          vt_fare: '5.00',
          vt_trips_per_day: 2,
        }),
        makeForm(),
        calendar
      )
      expect(r.calculatedVT).toBe(0)
    })

    it('calculates VT as fare * trips * workDays', () => {
      const r = calculatePayroll(
        makeProvider({
          vt_enabled: true,
          vt_fare: '5.00',
          vt_trips_per_day: 2,
        }),
        makeForm(),
        calendar
      )
      expect(r.calculatedVT).toBe(5 * 2 * 21) // R$ 210
    })

    it('deducts absence days from VT days', () => {
      const r = calculatePayroll(
        makeProvider({
          vt_enabled: true,
          vt_fare: '5.00',
          vt_trips_per_day: 2,
        }),
        makeForm({ absence_days: 3 }),
        calendar
      )

      expect(r.workDaysForVT).toBe(18)
      expect(r.calculatedVT).toBe(5 * 2 * 18) // R$ 180
    })

    it('never produces negative VT when absences exceed workDays', () => {
      const r = calculatePayroll(
        makeProvider({
          vt_enabled: true,
          vt_fare: '5.00',
          vt_trips_per_day: 2,
        }),
        makeForm({ absence_days: 30 }),
        calendar
      )

      expect(r.calculatedVT).toBe(0)
    })

    it('keeps VT outside totalDiscounts (it is a separate payment)', () => {
      const r = calculatePayroll(
        makeProvider({
          vt_enabled: true,
          vt_fare: '5.00',
          vt_trips_per_day: 2,
        }),
        makeForm(),
        calendar
      )

      expect(r.totalDiscounts).toBe(0)
      // And it is not included in finalValue either.
      expect(r.finalValue).toBe(2200)
    })
  })

  describe('advance', () => {
    it('calculates advance as a percentage of monthly value', () => {
      const r = calculatePayroll(
        makeProvider({ advance_enabled: true, advance_percentage: '40' }),
        makeForm(),
        calendar
      )
      expect(r.advanceValue).toBe(880) // 40% of 2200
    })

    it('subtracts advance from final value', () => {
      const r = calculatePayroll(
        makeProvider({ advance_enabled: true, advance_percentage: '40' }),
        makeForm(),
        calendar
      )
      expect(r.finalValue).toBe(2200 - 880)
    })
  })

  describe('final value', () => {
    it('computes monthly - advance + additionals - discounts', () => {
      const r = calculatePayroll(
        makeProvider({ advance_enabled: true, advance_percentage: '30' }),
        makeForm({
          overtime_hours_50: 10,
          holiday_hours: 5,
          night_hours: 10,
          late_minutes: 60,
          absence_days: 1,
          manual_discounts: 50,
        }),
        calendar
      )

      const expected = 2200 - 660 + r.totalAdditionals - r.totalDiscounts

      expect(r.finalValue).toBeCloseTo(expected, 10)
    })

    it('treats missing optional fields as zero', () => {
      // A newly opened form arrives with numeric fields undefined.
      const r = calculatePayroll(
        makeProvider(),
        { provider_id: 1, reference_month: '01/2026' } as PayrollFormInputs,
        calendar
      )

      expect(r.totalAdditionals).toBe(0)
      expect(r.totalDiscounts).toBe(0)
      expect(r.finalValue).toBe(2200)
    })
  })

  describe('numeric robustness', () => {
    it('accepts monthly_value with decimal places', () => {
      const r = calculatePayroll(
        makeProvider({ monthly_value: '3333.33', monthly_hours: 220 }),
        makeForm(),
        calendar
      )

      expect(r.hourlyRate).toBeCloseTo(3333.33 / 220, 10)
      expect(r.finalValue).toBeCloseTo(3333.33, 10)
    })

    it('documents missing guard for monthly_hours = 0', () => {
      // Not reachable from UI (monthly_hours is not in the provider form and
      // comes from backend), but the test records the current contract so adding
      // a guard is an explicit decision.
      //
      // Actual result is WORSE than Infinity: hourlyRate becomes Infinity and,
      // for unentered hours, `0 * Infinity` yields NaN — contaminating the total.
      const r = calculatePayroll(
        makeProvider({ monthly_hours: 0 }),
        makeForm({ overtime_hours_50: 1 }),
        calendar
      )

      expect(r.hourlyRate).toBe(Infinity)
      expect(r.totalOvertime).toBe(Infinity)
      expect(r.totalHoliday).toBeNaN() // 0 x Infinity
      expect(r.finalValue).toBeNaN()
    })
  })
})
