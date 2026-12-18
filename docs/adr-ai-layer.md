# ADR: Capa de IA opcional con fallback determinista

## Estado
Aceptado (2026-12-18).

## Contexto
AulaMentor AI requiere ofrecer explicaciones claras por tema débil, preguntas adicionales de práctica y un resumen ejecutivo para el docente, manteniendo costos controlados, baja latencia y operación continua aunque no exista una clave de proveedor externo o se agote la cuota.

## Decisión
1. **Invocación bajo demanda fuera de `POST /api/v1/attempts`:** la calificación y el cálculo del índice de dominio permanecen deterministas, rápidos y sin dependencias externas.
2. **Interfaz `AIClient` con fallback automático:** `apps/api/src/services/ai_service.py` define un protocolo `AIClient`. Sin `ANTHROPIC_API_KEY` (o ante error/timeout/JSON inválido), el servicio responde con explicaciones automáticas (`source: "adaptive"`) y preguntas tomadas del banco del curso o plantillas estructuradas (`source: "bank"`).
3. **Privacidad y aislamiento de respuestas:** los prompts y el hash de resumen docente excluyen nombres, correos y UIDs. En sets de práctica, `correct_index` se guarda exclusivamente en `practiceSetAnswers` (colección denegada al cliente en `firestore.rules`).
4. **Caché y límites de uso:** `aiFeedback` se indexa por hash de `(student_uid, course_id, attempt_id, topic, PROMPT_VERSION)` y `aiSummaries` por hash de las métricas agregadas. Los topes diarios (`aiUsage`) y de ráfaga devuelven `429 AI_QUOTA_EXCEEDED`.

## Runbook de operación
- **Cuota agotada (`429 AI_QUOTA_EXCEEDED`):** ajustar `AI_DAILY_LIMIT_PER_USER` o `AI_DAILY_LIMIT_GLOBAL` en las variables de entorno de la API.
- **Rotación de API key:** si alguna vez se habilita `ANTHROPIC_API_KEY` y requiere rotación, revocar la clave anterior en la consola del proveedor, cargar la nueva en Vercel (`apps/api`) y redesplegar. Mientras tanto el sistema continúa operando con fallback determinista.
- **Modo demo aislado:** mantener `DEMO_MODE=true` únicamente en el proyecto Firebase demo separado; nunca compartir base de datos ni credenciales con entornos reales.
