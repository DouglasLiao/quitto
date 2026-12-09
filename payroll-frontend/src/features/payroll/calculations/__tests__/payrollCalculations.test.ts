/**
 * Testes para payrollCalculations — o núcleo financeiro do frontend.
 *
 * Esta função calcula o valor a pagar exibido no preview ao vivo do
 * PayrollFormDialog. O backend tem a sua própria implementação em
 * `/payrolls/calculate/`; estes testes fixam o comportamento do lado do
 * cliente para que uma divergência futura apareça como falha, e não como
 * número errado na tela.
 *
 * Testa comportamento observável (valores retornados), não implementação.
 */

import { describe, it, expect } from 'vitest'
import { calculatePayroll } from 'src/features/payroll/calculations/payrollCalculations'
import type { Provider } from 'src/shared/types'
import type { PayrollFormInputs } from 'src/shared/components/dialogs/PayrollFormDialog'

/** Prestador base: R$ 2.200,00 / 220h ⇒ R$ 10,00 por hora. */
const makeProvider = (overrides: Partial<Provider> = {}): Provider => ({
  id: 1,
  name: 'Prestador Teste',
  role: 'Desenvolvedor',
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

/** Janeiro/2026: 21 dias úteis, 10 de descanso (valores de calendarUtils). */
const calendar = { workDays: 21, restDays: 10 }

describe('calculatePayroll', () => {
  describe('valor-hora', () => {
    it('deriva o valor-hora de monthly_value / monthly_hours', () => {
      const r = calculatePayroll(makeProvider(), makeForm(), calendar)
      expect(r.hourlyRate).toBe(10)
    })

    it('aplica os multiplicadores legais sobre o valor-hora', () => {
      const r = calculatePayroll(makeProvider(), makeForm(), calendar)

      expect(r.overtimeValue).toBe(15) // hora extra 50% ⇒ 1,5×
      expect(r.holidayValue).toBe(20) // feriado ⇒ 2×
      expect(r.nightValue).toBe(12) // adicional noturno ⇒ 1,2×
    })
  })

  describe('sem lançamentos', () => {
    it('paga exatamente o valor mensal quando não há adicionais nem descontos', () => {
      const r = calculatePayroll(makeProvider(), makeForm(), calendar)

      expect(r.totalAdditionals).toBe(0)
      expect(r.totalDiscounts).toBe(0)
      expect(r.finalValue).toBe(2200)
    })

    it('retorna tudo zerado quando nenhum prestador está selecionado', () => {
      const r = calculatePayroll(null, makeForm(), calendar)

      expect(r.hourlyRate).toBe(0)
      expect(r.finalValue).toBe(0)
      expect(r.advanceValue).toBe(0)
      expect(r.calculatedVT).toBe(0)
    })
  })

  describe('adicionais', () => {
    it('calcula horas extras a 1,5×', () => {
      const r = calculatePayroll(
        makeProvider(),
        makeForm({ overtime_hours_50: 10 }),
        calendar
      )
      expect(r.totalOvertime).toBe(150) // 10h × R$ 15
    })

    it('calcula horas de feriado a 2×', () => {
      const r = calculatePayroll(
        makeProvider(),
        makeForm({ holiday_hours: 5 }),
        calendar
      )
      expect(r.totalHoliday).toBe(100) // 5h × R$ 20
    })

    it('calcula adicional noturno a 1,2× e NÃO o inclui no DSR', () => {
      const r = calculatePayroll(
        makeProvider(),
        makeForm({ night_hours: 10 }),
        calendar
      )

      expect(r.totalNight).toBe(120) // 10h × R$ 12
      // DSR incide só sobre extras + feriado, por isso fica zero aqui.
      expect(r.dsrValue).toBe(0)
    })

    it('calcula o DSR como (extras + feriado) / dias úteis × dias de descanso', () => {
      const r = calculatePayroll(
        makeProvider(),
        makeForm({ overtime_hours_50: 10, holiday_hours: 5 }),
        calendar
      )

      // (150 + 100) / 21 × 10
      expect(r.dsrValue).toBeCloseTo((250 / 21) * 10, 10)
    })

    it('soma extras, feriado, noturno e DSR em totalAdditionals', () => {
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

  describe('descontos', () => {
    it('converte atrasos de minutos para horas sobre o valor-hora', () => {
      const r = calculatePayroll(
        makeProvider(),
        makeForm({ late_minutes: 90 }),
        calendar
      )
      expect(r.lateDiscount).toBe(15) // 90min = 1,5h × R$ 10
    })

    it('calcula falta como valor mensal / 30 por dia', () => {
      const r = calculatePayroll(
        makeProvider(),
        makeForm({ absence_days: 3 }),
        calendar
      )

      // Regra de 30 dias (não dias úteis): 2200 / 30 × 3
      expect(r.absenceDiscount).toBeCloseTo((2200 / 30) * 3, 10)
    })

    it('soma atraso, falta e descontos manuais em totalDiscounts', () => {
      const r = calculatePayroll(
        makeProvider(),
        makeForm({ late_minutes: 60, absence_days: 1, manual_discounts: 50 }),
        calendar
      )

      expect(r.totalDiscounts).toBeCloseTo(10 + 2200 / 30 + 50, 10)
    })
  })

  describe('vale-transporte', () => {
    it('não calcula VT quando vt_enabled é false', () => {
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

    it('calcula VT como tarifa × viagens × dias úteis', () => {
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

    it('desconta as faltas dos dias de VT', () => {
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

    it('nunca gera VT negativo quando as faltas excedem os dias úteis', () => {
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

    it('mantém o VT fora de totalDiscounts (é pagamento separado)', () => {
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
      // E também não entra no valor final.
      expect(r.finalValue).toBe(2200)
    })
  })

  describe('adiantamento', () => {
    it('calcula o adiantamento como percentual do valor mensal', () => {
      const r = calculatePayroll(
        makeProvider({ advance_enabled: true, advance_percentage: '40' }),
        makeForm(),
        calendar
      )
      expect(r.advanceValue).toBe(880) // 40% de 2200
    })

    it('subtrai o adiantamento do valor final', () => {
      const r = calculatePayroll(
        makeProvider({ advance_enabled: true, advance_percentage: '40' }),
        makeForm(),
        calendar
      )
      expect(r.finalValue).toBe(2200 - 880)
    })
  })

  describe('valor final', () => {
    it('compõe mensal − adiantamento + adicionais − descontos', () => {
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

    it('trata campos opcionais ausentes como zero', () => {
      // Um formulário recém-aberto chega com os numéricos undefined.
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

  describe('robustez numérica', () => {
    it('aceita monthly_value com casas decimais', () => {
      const r = calculatePayroll(
        makeProvider({ monthly_value: '3333.33', monthly_hours: 220 }),
        makeForm(),
        calendar
      )

      expect(r.hourlyRate).toBeCloseTo(3333.33 / 220, 10)
      expect(r.finalValue).toBeCloseTo(3333.33, 10)
    })

    it('documenta a ausência de guarda para monthly_hours = 0', () => {
      // Não é alcançável pela UI (monthly_hours não existe no formulário de
      // prestador e vem do backend), mas o teste registra o contrato atual
      // para que adicionar a guarda seja uma decisão explícita.
      //
      // O resultado real é PIOR que Infinity: o valor-hora vira Infinity e,
      // nas horas não lançadas, `0 * Infinity` produz NaN — que contamina o
      // total. O usuário veria "R$ NaN" na tela, não um número grande.
      const r = calculatePayroll(
        makeProvider({ monthly_hours: 0 }),
        makeForm({ overtime_hours_50: 1 }),
        calendar
      )

      expect(r.hourlyRate).toBe(Infinity)
      expect(r.totalOvertime).toBe(Infinity)
      expect(r.totalHoliday).toBeNaN() // 0 × Infinity
      expect(r.finalValue).toBeNaN()
    })
  })
})
