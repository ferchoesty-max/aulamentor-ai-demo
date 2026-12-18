import { describe, expect, it } from 'vitest'
import { extractApiError } from '~/composables/useApi'

describe('extractApiError', () => {
  it('extrae código y mensaje del envelope estándar de la API', () => {
    const err = {
      response: { status: 429 },
      data: {
        success: false,
        error: {
          code: 'AI_QUOTA_EXCEEDED',
          message: 'Límite diario alcanzado'
        }
      }
    }
    expect(extractApiError(err)).toEqual({
      status: 429,
      code: 'AI_QUOTA_EXCEEDED',
      message: 'Límite diario alcanzado'
    })
  })

  it('concatena errores de validación por campo cuando existen', () => {
    const err = {
      statusCode: 422,
      data: {
        error: {
          details: {
            fields: [
              { field: 'topic', message: 'requerido' },
              { field: 'course_id', message: 'inválido' }
            ]
          }
        }
      }
    }
    expect(extractApiError(err)).toEqual({
      status: 422,
      code: 'VALIDATION_ERROR',
      message: 'topic: requerido; course_id: inválido'
    })
  })

  it('usa valores seguros para errores desconocidos', () => {
    expect(extractApiError(null)).toEqual({
      status: 500,
      code: 'API_ERROR',
      message: 'Error inesperado al comunicarse con el servidor.'
    })
  })
})
