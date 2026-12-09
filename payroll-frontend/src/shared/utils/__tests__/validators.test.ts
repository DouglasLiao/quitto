/**
 * Tests for validators — CPF/CNPJ and form input validation.
 *
 * The documents used here have valid check digits verified against an
 * independent reference implementation. This ensures the test validates
 * the project implementation against actual tax authority rules, not itself.
 */

import { describe, it, expect } from 'vitest'
import {
  validateCPF,
  validateCNPJ,
  validateEmail,
  onlyLetters,
  onlyNumbers,
  formatCPF,
  formatCNPJ,
  isPositiveNumber,
  isNonNegativeNumber,
} from 'src/shared/utils/validators'

describe('validateCPF', () => {
  it.each([
    '529.982.247-25',
    '111.444.777-35',
    '123.456.789-09',
    '390.533.447-05',
  ])('accepts valid CPF %s', (cpf) => {
    expect(validateCPF(cpf)).toBe(true)
  })

  it('accepts unformatted CPF', () => {
    expect(validateCPF('52998224725')).toBe(true)
  })

  it('rejects CPF with wrong check digit', () => {
    expect(validateCPF('529.982.247-26')).toBe(false)
    expect(validateCPF('123.456.789-00')).toBe(false)
  })

  it.each([
    '111.111.111-11',
    '000.000.000-00',
    '222.222.222-22',
    '999.999.999-99',
  ])('rejects repeated sequence %s', (cpf) => {
    expect(validateCPF(cpf)).toBe(false)
  })

  it('rejects invalid length', () => {
    expect(validateCPF('123')).toBe(false)
    expect(validateCPF('5299822472')).toBe(false) // 10 digits
    expect(validateCPF('529982247251')).toBe(false) // 12 digits
    expect(validateCPF('')).toBe(false)
  })

  it('ignores arbitrary punctuation, validating only digits', () => {
    expect(validateCPF('529-982-247.25')).toBe(true)
    expect(validateCPF('  529982247 25  ')).toBe(true)
  })
})

describe('validateCNPJ', () => {
  it.each(['11.222.333/0001-81', '04.252.011/0001-10', '11.444.777/0001-61'])(
    'accepts valid CNPJ %s',
    (cnpj) => {
      expect(validateCNPJ(cnpj)).toBe(true)
    }
  )

  it('accepts unformatted CNPJ', () => {
    expect(validateCNPJ('11222333000181')).toBe(true)
  })

  it('rejects CNPJ with wrong check digit', () => {
    expect(validateCNPJ('11.222.333/0001-82')).toBe(false)
  })

  it('rejects repeated sequences and invalid length', () => {
    expect(validateCNPJ('00.000.000/0000-00')).toBe(false)
    expect(validateCNPJ('11.111.111/1111-11')).toBe(false)
    expect(validateCNPJ('112223330001')).toBe(false)
    expect(validateCNPJ('')).toBe(false)
  })

  it('does not confuse CPF with CNPJ', () => {
    expect(validateCNPJ('529.982.247-25')).toBe(false)
    expect(validateCPF('11.222.333/0001-81')).toBe(false)
  })
})

describe('validateEmail', () => {
  it.each([
    'admin@techsolutions.com',
    'user.name@example.com.br',
    'a+tag@sub.domain.org',
  ])('accepts %s', (email) => {
    expect(validateEmail(email)).toBe(true)
  })

  it.each(['no-at.com', '@no-user.com', 'no-domain@', 'a@b'])(
    'rejects %s',
    (email) => {
      expect(validateEmail(email)).toBe(false)
    }
  )

  it('treats empty as valid — email is an optional field', () => {
    // Intentional (`if (!email) return true`): ProviderDialog's Zod schema
    // declares email as `.optional()`, so absence is not a format error.
    // Required fields use `.min(1)`, not this validator.
    expect(validateEmail('')).toBe(true)
  })
})

describe('onlyLetters', () => {
  it('accepts names with accents and spaces', () => {
    expect(onlyLetters('João da Silva')).toBe(true)
    expect(onlyLetters('Ana Conceição')).toBe(true)
  })

  it('rejects digits and symbols', () => {
    expect(onlyLetters('João 123')).toBe(false)
    expect(onlyLetters('Ana@Silva')).toBe(false)
  })
})

describe('onlyNumbers', () => {
  it('distinguishes digits from text', () => {
    expect(onlyNumbers('12345')).toBe(true)
    expect(onlyNumbers('123a45')).toBe(false)
  })
})

describe('formatCPF / formatCNPJ', () => {
  it('formats CPF with mask 000.000.000-00', () => {
    expect(formatCPF('52998224725')).toBe('529.982.247-25')
  })

  it('formats CNPJ with mask 00.000.000/0000-00', () => {
    expect(formatCNPJ('11222333000181')).toBe('11.222.333/0001-81')
  })

  it('is idempotent on an already formatted value', () => {
    expect(formatCPF(formatCPF('52998224725'))).toBe('529.982.247-25')
    expect(formatCNPJ(formatCNPJ('11222333000181'))).toBe('11.222.333/0001-81')
  })
})

describe('isPositiveNumber', () => {
  it('accepts values greater than zero', () => {
    expect(isPositiveNumber('2200.00')).toBe(true)
    expect(isPositiveNumber(1)).toBe(true)
    expect(isPositiveNumber('0.01')).toBe(true)
  })

  it('rejects zero, negative values, and text', () => {
    expect(isPositiveNumber('0')).toBe(false)
    expect(isPositiveNumber(0)).toBe(false)
    expect(isPositiveNumber('-5')).toBe(false)
    expect(isPositiveNumber('abc')).toBe(false)
    expect(isPositiveNumber('')).toBe(false)
  })
})

describe('isNonNegativeNumber', () => {
  it('accepts zero — the difference from isPositiveNumber', () => {
    expect(isNonNegativeNumber('0')).toBe(true)
    expect(isNonNegativeNumber(0)).toBe(true)
  })

  it('rejects negative values and text', () => {
    expect(isNonNegativeNumber('-1')).toBe(false)
    expect(isNonNegativeNumber('abc')).toBe(false)
  })
})
