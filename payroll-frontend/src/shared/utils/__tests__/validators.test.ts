/**
 * Testes para validators — validação de CPF/CNPJ e entradas de formulário.
 *
 * Os documentos usados aqui têm dígitos verificadores corretos, conferidos
 * contra uma implementação de referência independente. Isso garante que o
 * teste valide a implementação do projeto contra a regra real da Receita, e
 * não contra ela mesma.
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
  ])('aceita o CPF válido %s', (cpf) => {
    expect(validateCPF(cpf)).toBe(true)
  })

  it('aceita CPF sem formatação', () => {
    expect(validateCPF('52998224725')).toBe(true)
  })

  it('rejeita CPF com dígito verificador errado', () => {
    expect(validateCPF('529.982.247-26')).toBe(false)
    expect(validateCPF('123.456.789-00')).toBe(false)
  })

  it.each([
    '111.111.111-11',
    '000.000.000-00',
    '222.222.222-22',
    '999.999.999-99',
  ])('rejeita a sequência repetida %s', (cpf) => {
    expect(validateCPF(cpf)).toBe(false)
  })

  it('rejeita comprimento incorreto', () => {
    expect(validateCPF('123')).toBe(false)
    expect(validateCPF('5299822472')).toBe(false) // 10 dígitos
    expect(validateCPF('529982247251')).toBe(false) // 12 dígitos
    expect(validateCPF('')).toBe(false)
  })

  it('ignora pontuação arbitrária, validando só os dígitos', () => {
    expect(validateCPF('529-982-247.25')).toBe(true)
    expect(validateCPF('  529982247 25  ')).toBe(true)
  })
})

describe('validateCNPJ', () => {
  it.each(['11.222.333/0001-81', '04.252.011/0001-10', '11.444.777/0001-61'])(
    'aceita o CNPJ válido %s',
    (cnpj) => {
      expect(validateCNPJ(cnpj)).toBe(true)
    }
  )

  it('aceita CNPJ sem formatação', () => {
    expect(validateCNPJ('11222333000181')).toBe(true)
  })

  it('rejeita CNPJ com dígito verificador errado', () => {
    expect(validateCNPJ('11.222.333/0001-82')).toBe(false)
  })

  it('rejeita sequências repetidas e comprimento incorreto', () => {
    expect(validateCNPJ('00.000.000/0000-00')).toBe(false)
    expect(validateCNPJ('11.111.111/1111-11')).toBe(false)
    expect(validateCNPJ('112223330001')).toBe(false)
    expect(validateCNPJ('')).toBe(false)
  })

  it('não confunde CPF com CNPJ', () => {
    expect(validateCNPJ('529.982.247-25')).toBe(false)
    expect(validateCPF('11.222.333/0001-81')).toBe(false)
  })
})

describe('validateEmail', () => {
  it.each([
    'admin@techsolutions.com',
    'user.name@example.com.br',
    'a+tag@sub.domain.org',
  ])('aceita %s', (email) => {
    expect(validateEmail(email)).toBe(true)
  })

  it.each(['sem-arroba.com', '@sem-usuario.com', 'sem-dominio@', 'a@b'])(
    'rejeita %s',
    (email) => {
      expect(validateEmail(email)).toBe(false)
    }
  )

  it('trata vazio como válido — email é campo opcional', () => {
    // Intencional (`if (!email) return true`): o schema Zod do ProviderDialog
    // declara email como `.optional()`, então a ausência não é um erro de
    // formato. Quem exige preenchimento usa `.min(1)`, não este validador.
    expect(validateEmail('')).toBe(true)
  })
})

describe('onlyLetters', () => {
  it('aceita nomes com acentos e espaços', () => {
    expect(onlyLetters('João da Silva')).toBe(true)
    expect(onlyLetters('Ana Conceição')).toBe(true)
  })

  it('rejeita dígitos e símbolos', () => {
    expect(onlyLetters('João 123')).toBe(false)
    expect(onlyLetters('Ana@Silva')).toBe(false)
  })
})

describe('onlyNumbers', () => {
  it('distingue dígitos de texto', () => {
    expect(onlyNumbers('12345')).toBe(true)
    expect(onlyNumbers('123a45')).toBe(false)
  })
})

describe('formatCPF / formatCNPJ', () => {
  it('formata CPF na máscara 000.000.000-00', () => {
    expect(formatCPF('52998224725')).toBe('529.982.247-25')
  })

  it('formata CNPJ na máscara 00.000.000/0000-00', () => {
    expect(formatCNPJ('11222333000181')).toBe('11.222.333/0001-81')
  })

  it('é idempotente sobre um valor já formatado', () => {
    expect(formatCPF(formatCPF('52998224725'))).toBe('529.982.247-25')
    expect(formatCNPJ(formatCNPJ('11222333000181'))).toBe('11.222.333/0001-81')
  })
})

describe('isPositiveNumber', () => {
  it('aceita valores maiores que zero', () => {
    expect(isPositiveNumber('2200.00')).toBe(true)
    expect(isPositiveNumber(1)).toBe(true)
    expect(isPositiveNumber('0.01')).toBe(true)
  })

  it('rejeita zero, negativos e texto', () => {
    expect(isPositiveNumber('0')).toBe(false)
    expect(isPositiveNumber(0)).toBe(false)
    expect(isPositiveNumber('-5')).toBe(false)
    expect(isPositiveNumber('abc')).toBe(false)
    expect(isPositiveNumber('')).toBe(false)
  })
})

describe('isNonNegativeNumber', () => {
  it('aceita zero — é a diferença em relação a isPositiveNumber', () => {
    expect(isNonNegativeNumber('0')).toBe(true)
    expect(isNonNegativeNumber(0)).toBe(true)
  })

  it('rejeita negativos e texto', () => {
    expect(isNonNegativeNumber('-1')).toBe(false)
    expect(isNonNegativeNumber('abc')).toBe(false)
  })
})
