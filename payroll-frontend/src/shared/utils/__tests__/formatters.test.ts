/**
 * Testes para formatters — formatação de moeda, data, percentual e horas.
 *
 * Moeda e data usam Intl, que depende do ICU do runtime. As asserções abaixo
 * normalizam o espaço (pt-BR usa NBSP / NNBSP entre "R$" e o número, variando
 * por versão de Node) para testar o comportamento e não o byte exato.
 */

import { describe, it, expect } from 'vitest'
import {
  formatCurrency,
  formatDate,
  formatDateTime,
  formatPercentage,
  formatHours,
} from 'src/shared/utils/formatters'

/** Troca qualquer espaço Unicode por espaço comum. */
const norm = (s: string) => s.replace(/\s/g, ' ')

describe('formatCurrency', () => {
  it('formata número no padrão brasileiro', () => {
    expect(norm(formatCurrency(2200))).toBe('R$ 2.200,00')
  })

  it('formata string numérica', () => {
    expect(norm(formatCurrency('2200.00'))).toBe('R$ 2.200,00')
  })

  it('sempre usa duas casas decimais', () => {
    expect(norm(formatCurrency(1))).toBe('R$ 1,00')
    expect(norm(formatCurrency(0.5))).toBe('R$ 0,50')
  })

  it('usa ponto como separador de milhar', () => {
    expect(norm(formatCurrency(1234567.89))).toBe('R$ 1.234.567,89')
  })

  it('formata valores negativos', () => {
    expect(norm(formatCurrency(-150.5))).toContain('150,50')
  })

  it('devolve R$ 0,00 para entradas não numéricas', () => {
    expect(norm(formatCurrency('abc'))).toBe('R$ 0,00')
    expect(norm(formatCurrency(''))).toBe('R$ 0,00')
    expect(norm(formatCurrency(NaN))).toBe('R$ 0,00')
  })

  it('formata zero sem cair no fallback', () => {
    expect(norm(formatCurrency(0))).toBe('R$ 0,00')
  })
})

describe('formatDate', () => {
  it('formata ISO para DD/MM/YYYY', () => {
    expect(formatDate('2026-01-15T00:00:00')).toBe('15/01/2026')
  })

  it('devolve "-" para string vazia', () => {
    expect(formatDate('')).toBe('-')
  })

  it('não estoura com data inválida', () => {
    expect(() => formatDate('não-é-data')).not.toThrow()
  })
})

describe('formatDateTime', () => {
  it('inclui a hora na saída', () => {
    const out = formatDateTime('2026-01-15T14:30:00')
    expect(out).toContain('15/01/2026')
    expect(out).toContain('14:30')
  })

  it('devolve "-" para string vazia', () => {
    expect(formatDateTime('')).toBe('-')
  })
})

describe('formatPercentage', () => {
  it('formata com duas casas e sufixo %', () => {
    expect(formatPercentage(12.5)).toBe('12.50%')
    expect(formatPercentage('40')).toBe('40.00%')
  })

  it('devolve 0% para entrada não numérica', () => {
    expect(formatPercentage('abc')).toBe('0%')
  })
})

describe('formatHours', () => {
  it('formato simples apenas sufixa "h"', () => {
    expect(formatHours(8)).toBe('8h')
    expect(formatHours(8.5)).toBe('8.5h')
  })

  it('formato detalhado converte a fração em minutos', () => {
    expect(formatHours(8.5, true)).toBe('8h30min')
    expect(formatHours(1.25, true)).toBe('1h15min')
  })

  it('formato detalhado omite os minutos quando são zero', () => {
    expect(formatHours(8, true)).toBe('8h')
  })

  it('arredonda os minutos no formato detalhado', () => {
    // 0,51h = 30,6min ⇒ 31min
    expect(formatHours(0.51, true)).toBe('0h31min')
  })

  it('devolve 0h para entrada não numérica', () => {
    expect(formatHours('abc')).toBe('0h')
  })
})
