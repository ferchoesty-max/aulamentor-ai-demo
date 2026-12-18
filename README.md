# AulaMentor AI (Demo Portafolio)

[![CI](https://github.com/ferchoesty-max/aulamentor-ai-demo/actions/workflows/ci.yml/badge.svg)](https://github.com/ferchoesty-max/aulamentor-ai-demo/actions/workflows/ci.yml)

Plataforma educativa de aprendizaje adaptativo con analítica docente, desarrollada como monorepo políglota: **Nuxt 4 (SPA)** + **Tailwind CSS 4 / DaisyUI 5** en `apps/web` y **Python Flask + Pydantic v2** sobre **Firebase Auth y Cloud Firestore** en `apps/api`.

Esta copia independiente (`ferchoesty-max/aulamentor-ai-demo`) aísla el despliegue de portafolio y la base de datos demo del repositorio escolar original.

## Demo en vivo

- **Web (Nuxt 4 SPA en Vercel):** https://aulamentor-ai.vercel.app
- **API (Flask + Pydantic en Vercel):** https://aulamentor-api.vercel.app/api/v1/health
- **Acceso rápido sin contraseña:** en `/login` usa **Probar demo (Estudiante)** o **Probar demo (Docente)** (autenticación mediante custom tokens de Firebase Auth en proyecto aislado `aulamentor-ai-demo`).

## Características principales

- **Evaluación segura y motor adaptativo determinista:** calificación en el servidor (`correct_index` nunca llega al cliente), dominio por tema (0 a 100) ponderando aciertos, dificultad y consistencia entre intentos.
- **Capa opcional de apoyo y práctica (con fallback determinista):** retroalimentación bajo demanda por recomendación (`Explícame esto`), sets de práctica de 3 preguntas (sin afectar el dominio oficial y con `correct_index` guardado aparte) y resumen ejecutivo agregado para el docente. Funciona por completo sin requerir ninguna API key de pago (`source: "adaptive"` / `source: "bank"`), y admite conectar un proveedor externo mediante la interfaz `AIClient` cuando se configure `ANTHROPIC_API_KEY`.
- **Seguridad reforzada:**
  - Registro público restringido al rol `student` (el rol `teacher` exige `admin` o un `TEACHER_INVITE_CODE` válido).
  - Errores `401` sin filtrar excepciones internas de Firebase.
  - Cabeceras de seguridad (`X-Content-Type-Options`, `Referrer-Policy`, `X-Frame-Options`) en API y frontend.
  - Límite diario por usuario y global (`aiUsage`) más límite de ráfaga por minuto.
  - Reglas de Firestore con `allow write: if false` en todas las colecciones.
- **Acceso demo sin contraseñas:** cuando `DEMO_MODE=true` en la API y `NUXT_PUBLIC_DEMO_MODE=true` en la web, el login ofrece botones de un clic (**Probar demo Estudiante** y **Probar demo Docente**) mediante tokens personalizados de Firebase Auth (`create_custom_token`) sin exponer contraseñas en el repositorio.
- **Exportación CSV:** el docente puede descargar el seguimiento del grupo en formato UTF-8 desde `/teacher/analytics`.

## Estructura del monorepo

```text
apps/api/         API REST en Flask + Pydantic v2 + Firebase Admin (desplegable en Vercel Python)
apps/web/         Frontend Nuxt 4 SPA + Pinia + Tailwind 4 + DaisyUI 5 (desplegable en Vercel)
firebase/         Reglas de seguridad e índices de Cloud Firestore
docs/             Arquitectura, contratos de API, modelo de datos y ADR de la capa de IA
tests/            59 pruebas automatizadas con pytest y Firestore en memoria
.github/          CI (ruff, pytest-cov >= 80%, ESLint, vue-tsc, Vitest, nuxt generate) y Dependabot
```

## Variables de entorno

### API (`apps/api`)
- `FIREBASE_PROJECT_ID`: ID del proyecto Firebase aislado.
- `FIREBASE_SERVICE_ACCOUNT_JSON`: JSON de cuenta de servicio (secreto solo en servidor).
- `CORS_ORIGINS`: orígenes permitidos separados por coma.
- `DEMO_MODE`: `true` solo en entornos demo para habilitar `POST /api/v1/auth/demo`.
- `TEACHER_INVITE_CODE`: código opcional para elevar una cuenta a `teacher`.
- `FLASK_DEBUG`: `false` por defecto (solo `true` en desarrollo local).
- `AI_DAILY_LIMIT_PER_USER` (`10`), `AI_DAILY_LIMIT_GLOBAL` (`200`), `AI_BURST_LIMIT_PER_MIN` (`5`).
- `ANTHROPIC_API_KEY`: opcional; si está vacía se activa el fallback determinista automático.

### Web (`apps/web`)
- `NUXT_PUBLIC_API_BASE_URL`: URL pública de la API Flask.
- `NUXT_PUBLIC_DEMO_MODE`: `true` para mostrar los botones de acceso demo sin contraseña.
- `NUXT_PUBLIC_FIREBASE_API_KEY`, `NUXT_PUBLIC_FIREBASE_AUTH_DOMAIN`, `NUXT_PUBLIC_FIREBASE_PROJECT_ID`, `NUXT_PUBLIC_FIREBASE_STORAGE_BUCKET`, `NUXT_PUBLIC_FIREBASE_MESSAGING_SENDER_ID`, `NUXT_PUBLIC_FIREBASE_APP_ID`.

## Comandos locales

```bash
# API
pip install -r apps/api/requirements.txt -r apps/api/requirements-dev.txt
ruff check apps/api tests
pytest --cov=apps/api/src/services --cov-fail-under=80 tests

# Web
npm install
npm run lint
npm run typecheck
npm test
npm run build:web
```

## Despliegue en Vercel

1. **API (`aulamentor-api`):** importar `ferchoesty-max/aulamentor-ai-demo` con Root Directory `apps/api` (`apps/api/vercel.json` enruta hacia `api/index.py`).
2. **Web (`aulamentor-ai`):** importar `ferchoesty-max/aulamentor-ai-demo` con Root Directory `apps/web` (`apps/web/vercel.json` genera `.output/public` con rewrite SPA).
3. Actualizar `CORS_ORIGINS` en `aulamentor-api` con la URL pública de `aulamentor-ai`.
