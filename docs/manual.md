# Manual de Operación — AulaMentor AI

Guía paso a paso para recorrer el sistema completo (prueba final: *dos alumnos resuelven el mismo diagnóstico con respuestas distintas y reciben actividades diferentes justificadas*).

> Local: web `http://localhost:3000` · API `http://127.0.0.1:8000`.

## 1. Acceso de prueba (sin contraseñas en el repositorio)

Con `DEMO_MODE=true` en la API y `NUXT_PUBLIC_DEMO_MODE=true` en el frontend, la pantalla `/login` muestra dos botones de acceso rápido que emiten tokens personalizados de Firebase Auth (`POST /api/v1/auth/demo`):

- **Probar demo (Estudiante)** (`demo-student-aulamentor`)
- **Probar demo (Docente)** (`demo-teacher-aulamentor`)

Todo registro público en `/login` crea cuentas con rol `student`. Para obtener rol `teacher` hace falta un código válido en `TEACHER_INVITE_CODE` o asignación por un administrador (`admin`). Solo un administrador puede otorgar el rol `admin`.

## 2. Recorrido del docente (`docente@aulamentor.test`)

1. Inicia sesión en `/login`. El sistema te lleva a **Cursos** (`/teacher/courses`).
2. Revisa el curso **Estructuras de Datos y Algoritmos (EDA-101)** con sus 3 temas. Puedes crear otro con **Registrar Nuevo Curso** (título, código único, temas) y **Guardar Curso**. Editar o archivar un curso (baja lógica) se hace por la API: `PATCH` / `DELETE /api/v1/courses/<id>`.
3. Entra a **Preguntas** (`/teacher/questions`): el banco muestra tema, dificultad (1 básica, 2 media, 3 alta), opciones y respuesta correcta (solo visible para el docente). Crea preguntas con **Guardar Pregunta**; editarlas o desactivarlas (baja lógica) se hace por la API: `PATCH` / `DELETE /api/v1/courses/<id>/questions/<qid>`.
4. **Falla controlada (validación):** intenta crear una pregunta con menos de 4 opciones o sin respuesta correcta. La API responde `422 VALIDATION_ERROR` y la pantalla muestra el campo con error.
5. **Falla controlada (permisos):** con la sesión de un alumno, abre una ruta de docente o llama `GET /api/v1/courses/<id>/analytics`; la API responde `403 FORBIDDEN`.
6. Después de que los alumnos presenten el examen, abre el **Panel consolidado** (`/teacher/analytics`): promedio del grupo, tabla por estudiante, temas en alerta (dominio promedio menor a 60) y el tema más débil del grupo.
7. **Asignar refuerzo manual:** en el panel elige al estudiante, el tema, título y descripción de la actividad → queda en sus recomendaciones como "asignada por el docente".

## 3. Recorrido de los alumnos (`alumno1@…` y `alumno2@…`)

1. Inicia sesión y en el catálogo (`/student/courses`) pulsa **Inscribirme** en EDA-101.
2. Pulsa **Presentar examen**. Las preguntas llegan sin la respuesta correcta. Responde todas y pulsa **Enviar evaluación**.
3. El sistema califica en el servidor y muestra puntaje (ponderado por dificultad) y desglose por tema.
4. En **Progreso y Recomendaciones** (`/student/progress`) revisa el dominio por tema y las recomendaciones con su explicación (aciertos, dificultad e intento). Avanza cada actividad: *Pendiente → En progreso → Completada*.
5. **Prueba final:**
   - Alumno 1: acierta todo el Tema 1 y falla el Tema 2.
   - Alumno 2: falla el Tema 1 y acierta el Tema 2 y el 3.
   - Compara sus pantallas de progreso: reciben actividades distintas, cada una justificada.
6. **Fallas controladas del alumno:** enviar el examen sin responder todas las preguntas (la pantalla lo bloquea; por API, `422`), o abrir el examen de un curso sin inscribirse (`403 NOT_ENROLLED`), o inscribirse dos veces (`409 ALREADY_ENROLLED`).

## 4. Verificación técnica

```bash
.\.venv\Scripts\Activate.ps1
python -m pytest tests -v
```

## 5. Errores frecuentes

| Código | Significado | Qué hacer |
|---|---|---|
| `401 UNAUTHENTICATED` | Sin sesión o token vencido | Volver a iniciar sesión |
| `403 FORBIDDEN` | El rol no tiene permiso | Usar la cuenta correcta |
| `403 NOT_ENROLLED` | Falta inscripción | Inscribirse en el curso |
| `409 ALREADY_ENROLLED` | Ya estás inscrito | Continuar al examen |
| `409 INVALID_STATUS_TRANSITION` | Salto de estado no permitido | Seguir el orden pendiente → en progreso → completada |
| `422 VALIDATION_ERROR` | Datos inválidos | Corregir el campo indicado |
