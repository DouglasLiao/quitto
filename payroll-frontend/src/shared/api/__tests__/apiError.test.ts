/**
 * Testes para apiError — o parser do envelope de erro do backend.
 *
 * Contrato (core.exceptions.custom_exception_handler):
 *   { "error": { "code", "message", "field_errors": { campo: string[] } } }
 *
 * Importa porque é o que decide se o usuário vê a mensagem real do backend
 * ("Folha já fechada não pode ser reaberta") ou um ruído de transporte
 * ("Request failed with status code 400").
 */

import { describe, it, expect } from 'vitest'
import { AxiosError } from 'axios'
import { extractApiError, getFieldErrors } from 'src/shared/api/apiError'

const GENERIC = 'Ocorreu um erro. Tente novamente.'

/** Monta um AxiosError com o envelope do backend na resposta. */
const makeAxiosError = (data: unknown, status = 400): AxiosError => {
  const err = new AxiosError('Request failed with status code ' + status)
  err.response = {
    data,
    status,
    statusText: 'Bad Request',
    headers: {},
    config: {} as never,
  }
  return err
}

describe('extractApiError', () => {
  it('prefere a mensagem do envelope do backend', () => {
    const err = makeAxiosError({
      error: {
        code: 'invalid_state',
        message: 'Folha já fechada não pode ser reaberta',
      },
    })

    expect(extractApiError(err)).toBe('Folha já fechada não pode ser reaberta')
  })

  it('NÃO vaza a mensagem de transporte do axios quando há envelope', () => {
    const err = makeAxiosError({
      error: { message: 'Prestador inativo' },
    })

    expect(extractApiError(err)).not.toContain('status code')
  })

  it('cai para o primeiro field_error quando não há message', () => {
    const err = makeAxiosError({
      error: {
        field_errors: {
          document: ['CPF inválido', 'CPF já cadastrado'],
        },
      },
    })

    expect(extractApiError(err)).toBe('CPF inválido')
  })

  it('ignora field_errors vazio e segue para o fallback', () => {
    const err = makeAxiosError({ error: { field_errors: { document: [] } } })

    // Sem message e sem erro de campo utilizável, sobra a mensagem do axios.
    expect(extractApiError(err)).toContain('status code')
  })

  it('usa a mensagem do axios quando a resposta não tem envelope', () => {
    const err = makeAxiosError({ detail: 'algo diferente' })

    expect(extractApiError(err)).toBe('Request failed with status code 400')
  })

  it('devolve a mensagem genérica para erro sem resposta nem mensagem', () => {
    expect(extractApiError({})).toBe(GENERIC)
    expect(extractApiError(null)).toBe(GENERIC)
    expect(extractApiError(undefined)).toBe(GENERIC)
  })

  describe('fallback do chamador', () => {
    it('a mensagem do backend vence o fallback', () => {
      const err = makeAxiosError({
        error: { message: 'Empresa já aprovada' },
      })

      expect(extractApiError(err, 'Erro ao aprovar empresa.')).toBe(
        'Empresa já aprovada'
      )
    })

    it('o field_error vence o fallback', () => {
      const err = makeAxiosError({
        error: { field_errors: { plan: ['Plano inexistente'] } },
      })

      expect(extractApiError(err, 'Erro ao atualizar assinatura.')).toBe(
        'Plano inexistente'
      )
    })

    it('usa o fallback quando o backend não diz nada de útil', () => {
      const err = makeAxiosError({ detail: 'sem envelope' }, 500)

      expect(extractApiError(err, 'Erro ao aprovar empresa.')).toBe(
        'Erro ao aprovar empresa.'
      )
    })

    it('o fallback tem precedência sobre a mensagem de transporte do axios', () => {
      const err = makeAxiosError({}, 400)

      // Sem fallback vazaria "Request failed with status code 400".
      expect(extractApiError(err)).toContain('status code')
      expect(extractApiError(err, 'Erro ao remover template.')).toBe(
        'Erro ao remover template.'
      )
    })

    it('usa o fallback para erro sem resposta alguma', () => {
      expect(extractApiError(new Error('network'), 'Erro ao baixar.')).toBe(
        'Erro ao baixar.'
      )
    })
  })

  it('não estoura com formatos inesperados', () => {
    expect(() => extractApiError('string solta')).not.toThrow()
    expect(() => extractApiError(42)).not.toThrow()
    expect(() => extractApiError(makeAxiosError(null))).not.toThrow()
  })
})

describe('getFieldErrors', () => {
  it('extrai o mapa de erros por campo', () => {
    const err = makeAxiosError({
      error: {
        field_errors: {
          document: ['CPF inválido'],
          email: ['Email já utilizado'],
        },
      },
    })

    expect(getFieldErrors(err)).toEqual({
      document: ['CPF inválido'],
      email: ['Email já utilizado'],
    })
  })

  it('devolve objeto vazio quando não há erros de campo', () => {
    expect(getFieldErrors(makeAxiosError({ error: { message: 'x' } }))).toEqual(
      {}
    )
    expect(getFieldErrors({})).toEqual({})
    expect(getFieldErrors(null)).toEqual({})
  })

  it('devolve objeto vazio — nunca undefined — para erro desconhecido', () => {
    // Os formulários fazem spread do retorno; undefined quebraria a tela.
    const result = getFieldErrors('qualquer coisa')
    expect(result).toEqual({})
    expect(result).not.toBeUndefined()
  })
})
