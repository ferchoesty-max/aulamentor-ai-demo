<template>
  <div class="space-y-6">
    <div class="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between am-fade-up">
      <div>
        <h1 class="text-3xl font-extrabold tracking-tight text-[#333333]">
          Analítica <span class="text-[#005bbd]">Grupal</span>
        </h1>
        <p class="mt-1 text-sm font-medium text-[#003770]/80">
          Revisa el progreso del grupo y asigna refuerzos por estudiante.
        </p>
      </div>
      <div class="w-full sm:w-80">
        <label for="analytics-course" class="sr-only">Seleccionar curso</label>
        <select
          id="analytics-course"
          v-model="selectedCourseId"
          class="am-input-pill w-full bg-white px-4 py-2.5 text-sm font-medium text-[#333333]"
          :disabled="coursesLoading || courses.length === 0"
          @change="onCourseChange"
        >
          <option disabled value="">Selecciona un curso...</option>
          <option v-for="course in courses" :key="course.id" :value="course.id">
            {{ course.code }} - {{ course.title }}
          </option>
        </select>
      </div>
    </div>

    <div
      v-if="pageError"
      role="alert"
      class="rounded-[16px] border border-[#f00717]/30 bg-[#f00717]/10 px-4 py-3 text-sm font-medium text-[#b4232d]"
    >
      {{ pageError }}
    </div>

    <div v-if="coursesLoading" class="cb-card flex justify-center p-12" aria-label="Cargando cursos">
      <span class="loading loading-spinner loading-lg text-[#007afc]"></span>
    </div>

    <div v-else-if="courses.length === 0" class="cb-card p-8 text-center text-sm text-[#686869]">
      No hay cursos disponibles para consultar.
    </div>

    <div v-else-if="!selectedCourseId" class="cb-card p-8 text-center text-sm text-[#686869]">
      Selecciona un curso para consultar la analítica de tu grupo.
    </div>

    <div v-else-if="analyticsLoading" class="cb-card flex justify-center p-12" aria-label="Cargando analítica">
      <span class="loading loading-spinner loading-lg text-[#007afc]"></span>
    </div>

    <template v-else-if="analytics">
      <div class="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3 am-fade-up am-delay-1">
        <article v-for="item in summaryCards" :key="item.label" class="cb-card am-card-hover p-5">
          <p class="text-xs font-semibold uppercase tracking-wider text-[#686869]">{{ item.label }}</p>
          <p class="mt-1 text-3xl font-extrabold text-[#007afc]">{{ item.value }}</p>
        </article>
      </div>

      <section
        v-if="analytics.weakest_topic"
        class="cb-card flex flex-col gap-3 border-l-4 p-5 sm:flex-row sm:items-center sm:justify-between"
        :class="analytics.weakest_topic.alert ? 'border-l-[#f00717]' : 'border-l-[#007afc]'"
        aria-labelledby="weakest-topic-title"
      >
        <div>
          <p class="text-xs font-bold uppercase tracking-wider text-[#686869]">Tema más débil</p>
          <h2 id="weakest-topic-title" class="mt-1 text-lg font-extrabold text-[#333333]">
            {{ analytics.weakest_topic.topic }}
          </h2>
        </div>
        <div class="flex flex-wrap items-center gap-2">
          <span class="am-chip-muted">Dominio promedio: {{ formatPercent(analytics.weakest_topic.average_mastery) }}</span>
          <span
            class="rounded-full px-3 py-1 text-xs font-bold"
            :class="analytics.weakest_topic.alert ? 'bg-[#f00717]/10 text-[#b4232d]' : 'bg-[#01b574]/15 text-[#087a51]'"
          >
            {{ analytics.weakest_topic.alert ? 'Requiere atención' : 'Sin alerta crítica' }}
          </span>
        </div>
      </section>
      <section v-else class="cb-card p-5 text-sm text-[#686869]">
        Aún no hay resultados suficientes para identificar el tema más débil.
      </section>

      <!-- Resumen del grupo (fallback determinista o IA) -->
      <section class="cb-card p-5 space-y-3 border border-[#007afc]/20 bg-[#f8fbff]" aria-labelledby="group-summary-title">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <div class="flex flex-wrap items-center gap-2">
            <h2 id="group-summary-title" class="text-lg font-extrabold text-[#333333]">Resumen del grupo</h2>
            <span
              v-if="aiSummary"
              class="px-2.5 py-0.5 rounded-full text-[11px] font-bold"
              :class="aiSummary.source === 'ai' ? 'bg-[#005bbd] text-white' : 'bg-[#003770] text-white'"
            >
              {{ aiSummary.source === 'ai' ? 'IA' : 'Automático' }}
            </span>
          </div>
          <button
            type="button"
            class="min-h-[44px] rounded-full border border-[#003770]/25 bg-white px-4 py-2 text-xs font-bold text-[#003770] hover:bg-[#f4f7fe] transition-colors cursor-pointer disabled:opacity-60"
            :disabled="aiSummaryLoading"
            @click="fetchAiSummary(Boolean(aiSummary))"
          >
            <span v-if="aiSummaryLoading" class="loading loading-spinner loading-xs mr-1"></span>
            {{ aiSummary ? 'Regenerar resumen' : 'Generar resumen del grupo' }}
          </button>
        </div>

        <p v-if="aiSummaryError" role="alert" class="text-xs font-medium text-[#b4232d]">
          {{ aiSummaryError }}
        </p>

        <div v-if="aiSummary" class="space-y-3">
          <p class="text-sm text-[#1e293b] leading-relaxed">{{ aiSummary.summary }}</p>
          <ul v-if="aiSummary.suggested_actions.length" class="space-y-1.5 list-disc list-inside text-sm text-[#334155]">
            <li v-for="action in aiSummary.suggested_actions" :key="action">{{ action }}</li>
          </ul>
          <p class="text-xs text-[#475569]">{{ aiSummary.note }}</p>
        </div>
        <p v-else class="text-xs text-[#475569]">
          Genera un resumen ejecutivo con los temas críticos y acciones sugeridas usando únicamente métricas agregadas (sin datos personales).
        </p>
      </section>

      <section class="space-y-3 am-fade-up am-delay-2">
        <div class="flex items-center justify-between gap-3">
          <div>
            <h2 class="text-lg font-extrabold text-[#333333]">Desempeño por tema</h2>
            <p class="text-xs text-[#686869]">Dominio, precisión y estudiantes que necesitan refuerzo.</p>
          </div>
          <span class="am-chip-muted shrink-0">{{ analytics.topics.length }} temas</span>
        </div>

        <div v-if="analytics.topics.length === 0" class="cb-card p-6 text-center text-sm text-[#686869]">
          Este curso no tiene temas registrados.
        </div>
        <div v-else class="am-table-card">
          <div class="overflow-x-auto">
            <table class="w-full min-w-[760px] border-collapse text-left text-sm">
              <thead>
                <tr class="am-table-head font-semibold">
                  <th class="px-5 py-3.5">Tema</th>
                  <th class="px-4 py-3.5">Dominio promedio</th>
                  <th class="px-4 py-3.5">Precisión promedio</th>
                  <th class="px-4 py-3.5">Tasa de fallo</th>
                  <th class="px-4 py-3.5">Necesitan refuerzo</th>
                  <th class="px-5 py-3.5">Estado</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-[#e6e7e9]">
                <tr v-for="topic in analytics.topics" :key="topic.topic" class="hover:bg-[#f4f7fe]/70">
                  <td class="px-5 py-3.5 font-bold text-[#333333]">{{ topic.topic }}</td>
                  <td class="whitespace-nowrap px-4 py-3.5">{{ formatPercent(topic.average_mastery) }}</td>
                  <td class="whitespace-nowrap px-4 py-3.5">{{ formatPercent(topic.average_accuracy) }}</td>
                  <td class="whitespace-nowrap px-4 py-3.5">{{ formatPercent(topic.failure_rate) }}</td>
                  <td class="px-4 py-3.5">{{ topic.students_needing_reinforcement }}</td>
                  <td class="px-5 py-3.5">
                    <span
                      class="rounded-full px-3 py-1 text-xs font-semibold"
                      :class="topic.alert ? 'bg-[#f00717]/10 text-[#b4232d]' : 'bg-[#01b574]/15 text-[#087a51]'"
                    >
                      {{ topic.alert ? 'Alerta' : 'Estable' }}
                    </span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </section>

      <section class="space-y-3 am-fade-up am-delay-3">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 class="text-lg font-extrabold text-[#333333]">Seguimiento por estudiante</h2>
            <p class="text-xs text-[#686869]">Consulta intentos, dominio y recomendaciones abiertas.</p>
          </div>
          <div class="flex items-center gap-2.5">
            <span class="am-chip-muted">{{ analytics.students.length }} estudiantes</span>
            <button
              v-if="analytics.students.length > 0"
              type="button"
              class="min-h-[44px] rounded-full border border-[#003770]/25 bg-white px-4 py-2 text-xs font-bold text-[#003770] hover:bg-[#f4f7fe] transition-colors cursor-pointer"
              @click="exportStudentsCsv"
            >
              Exportar CSV
            </button>
          </div>
        </div>

        <div v-if="analytics.students.length === 0" class="cb-card p-6 text-center text-sm text-[#686869]">
          No hay estudiantes inscritos en este curso.
        </div>
        <div v-else class="am-table-card">
          <div class="overflow-x-auto">
            <table class="w-full min-w-[1120px] border-collapse text-left text-sm">
              <thead>
                <tr class="am-table-head font-semibold">
                  <th class="px-5 py-3.5">Estudiante</th>
                  <th class="px-4 py-3.5">Intentos</th>
                  <th class="px-4 py-3.5">Última calificación</th>
                  <th class="px-4 py-3.5">Mejor calificación</th>
                  <th class="px-4 py-3.5">Dominio promedio</th>
                  <th class="px-4 py-3.5">Tema más débil</th>
                  <th class="px-4 py-3.5">Refuerzos abiertos</th>
                  <th class="px-5 py-3.5 text-right">Acción</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-[#e6e7e9]">
                <tr v-for="student in analytics.students" :key="student.student_uid" class="hover:bg-[#f4f7fe]/70">
                  <td class="max-w-[220px] px-5 py-3.5 font-bold text-[#333333]">
                    <span class="block truncate" :title="student.student_name || student.student_uid">
                      {{ student.student_name || student.student_uid }}
                    </span>
                  </td>
                  <td class="px-4 py-3.5">{{ student.attempts_count }}</td>
                  <td class="whitespace-nowrap px-4 py-3.5">{{ formatPercent(student.last_score) }}</td>
                  <td class="whitespace-nowrap px-4 py-3.5">{{ formatPercent(student.best_score) }}</td>
                  <td class="whitespace-nowrap px-4 py-3.5">{{ formatPercent(student.average_mastery) }}</td>
                  <td class="px-4 py-3.5">{{ student.weakest_topic || '—' }}</td>
                  <td class="px-4 py-3.5">{{ student.open_recommendations }}</td>
                  <td class="px-5 py-3.5 text-right">
                    <button
                      type="button"
                      class="am-btn-cta whitespace-nowrap px-3.5 py-2 text-xs"
                      @click="openRecommendationForm(student)"
                    >
                      Asignar refuerzo
                    </button>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </section>
    </template>

    <div
      v-if="recommendationStudent"
      class="fixed inset-0 z-50 flex items-center justify-center overflow-y-auto bg-[#003770]/55 p-3 sm:p-6"
      @click.self="closeRecommendationForm"
    >
      <section
        role="dialog"
        aria-modal="true"
        aria-labelledby="recommendation-title"
        class="my-auto w-full max-w-xl rounded-[20px] border border-[#e6e7e9] bg-[#f4f7fe] p-5 shadow-[0_18px_45px_rgba(0,55,112,0.25)] sm:p-6"
      >
        <div class="mb-4 flex items-start justify-between gap-3">
          <div>
            <h2 id="recommendation-title" class="text-xl font-extrabold text-[#333333]">Asignar refuerzo</h2>
            <p class="mt-1 text-sm text-[#686869]">
              Para {{ recommendationStudent.student_name || recommendationStudent.student_uid }}
            </p>
          </div>
          <button
            type="button"
            aria-label="Cerrar formulario"
            class="rounded-full px-3 py-1 text-lg font-bold text-[#686869] hover:bg-white"
            :disabled="submittingRecommendation"
            @click="closeRecommendationForm"
          >
            ×
          </button>
        </div>

        <div
          v-if="formError"
          role="alert"
          class="mb-4 rounded-[16px] border border-[#f00717]/30 bg-[#f00717]/10 px-3.5 py-2.5 text-sm font-medium text-[#b4232d]"
        >
          {{ formError }}
        </div>

        <form class="space-y-3.5" @submit.prevent="assignRecommendation">
          <div class="space-y-1">
            <label for="recommendation-topic" class="block text-xs font-semibold text-[#333333]">Tema</label>
            <select
              id="recommendation-topic"
              v-model="recommendationForm.topic"
              required
              minlength="2"
              class="am-input-pill w-full bg-white px-4 py-2.5 text-sm text-[#333333]"
            >
              <option disabled value="">Selecciona un tema...</option>
              <option v-for="topic in analytics?.course.topics ?? []" :key="topic" :value="topic">
                {{ topic }}
              </option>
            </select>
          </div>
          <div class="space-y-1">
            <label for="recommendation-title-input" class="block text-xs font-semibold text-[#333333]">Título de la actividad</label>
            <input
              id="recommendation-title-input"
              v-model="recommendationForm.activity_title"
              type="text"
              required
              minlength="3"
              maxlength="120"
              class="am-input-pill w-full px-4 py-2.5 text-sm text-[#333333]"
            />
          </div>
          <div class="space-y-1">
            <label for="recommendation-description" class="block text-xs font-semibold text-[#333333]">Descripción de la actividad</label>
            <textarea
              id="recommendation-description"
              v-model="recommendationForm.activity_description"
              required
              minlength="5"
              maxlength="1000"
              rows="3"
              class="am-input-pill w-full px-4 py-2.5 text-sm text-[#333333]"
            ></textarea>
          </div>
          <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div class="space-y-1">
              <label for="recommendation-level" class="block text-xs font-semibold text-[#333333]">Nivel recomendado</label>
              <select
                id="recommendation-level"
                v-model.number="recommendationForm.recommended_level"
                class="am-input-pill w-full bg-white px-4 py-2.5 text-sm text-[#333333]"
              >
                <option :value="1">1 - Básico</option>
                <option :value="2">2 - Intermedio</option>
                <option :value="3">3 - Avanzado</option>
              </select>
            </div>
            <div class="space-y-1">
              <label for="recommendation-note" class="block text-xs font-semibold text-[#333333]">Nota (opcional)</label>
              <input
                id="recommendation-note"
                v-model="recommendationForm.note"
                type="text"
                maxlength="500"
                class="am-input-pill w-full px-4 py-2.5 text-sm text-[#333333]"
              />
            </div>
          </div>
          <div class="flex flex-col-reverse gap-2 pt-2 sm:flex-row sm:justify-end">
            <button
              type="button"
              class="rounded-full border border-[#e6e7e9] bg-white px-5 py-2.5 text-sm font-semibold text-[#333333] hover:bg-[#f4f7fe]"
              :disabled="submittingRecommendation"
              @click="closeRecommendationForm"
            >
              Cancelar
            </button>
            <button type="submit" class="am-btn-cta px-5 py-2.5 text-sm" :disabled="submittingRecommendation">
              <span v-if="submittingRecommendation" class="loading loading-spinner loading-xs"></span>
              {{ submittingRecommendation ? 'Asignando...' : 'Confirmar refuerzo' }}
            </button>
          </div>
        </form>
      </section>
    </div>
  </div>
</template>

<script setup lang="ts">
interface Course {
  id: string
  title: string
  code: string
}

interface TopicAnalytics {
  topic: string
  average_mastery: number | null
  average_accuracy: number | null
  failure_rate: number | null
  students_needing_reinforcement: number
  alert: boolean
}

interface StudentAnalytics {
  student_uid: string
  student_name: string
  attempts_count: number
  last_score: number | null
  best_score: number | null
  average_mastery: number | null
  weakest_topic: string | null
  open_recommendations: number
}

interface CourseAnalytics {
  course: {
    id: string
    title: string
    code: string
    topics: string[]
  }
  summary: {
    students_enrolled: number
    students_with_attempts: number
    total_attempts: number
    average_score: number | null
    average_mastery: number | null
    open_recommendations: number
  }
  weakest_topic: TopicAnalytics | null
  topics: TopicAnalytics[]
  students: StudentAnalytics[]
}

const { request } = useApi()
const { playClick, playPop, playSuccess, playError } = useUiSound()
const { pushNotification, refreshNotifications } = useNotifications()

interface GroupAiSummary {
  summary: string
  critical_topics: Array<{ topic: string; average_mastery: number; failure_rate: number | null; students_needing_reinforcement: number }>
  suggested_actions: string[]
  source: 'ai' | 'adaptive'
  ai_available: boolean
  note: string
}

const courses = ref<Course[]>([])
const analytics = ref<CourseAnalytics | null>(null)
const aiSummary = ref<GroupAiSummary | null>(null)
const aiSummaryLoading = ref(false)
const aiSummaryError = ref('')
const selectedCourseId = ref('')
const coursesLoading = ref(true)
const analyticsLoading = ref(false)
const submittingRecommendation = ref(false)
const pageError = ref('')
const formError = ref('')
const recommendationStudent = ref<StudentAnalytics | null>(null)
const analyticsRequestId = ref(0)

const recommendationForm = reactive({
  topic: '',
  activity_title: '',
  activity_description: '',
  recommended_level: 2,
  note: ''
})

const summaryCards = computed(() => {
  const summary = analytics.value?.summary
  if (!summary) return []
  return [
    { label: 'Estudiantes inscritos', value: summary.students_enrolled },
    { label: 'Con intentos', value: summary.students_with_attempts },
    { label: 'Intentos totales', value: summary.total_attempts },
    { label: 'Calificación promedio', value: formatPercent(summary.average_score) },
    { label: 'Dominio promedio', value: formatPercent(summary.average_mastery) },
    { label: 'Refuerzos abiertos', value: summary.open_recommendations }
  ]
})

const formatPercent = (value: number | null) => value === null ? '—' : `${value}%`

const formatApiError = (err: unknown) => {
  const { status, code, message } = extractApiError(err)
  const hint = status === 403
    ? 'No tienes permisos para realizar esta acción en el curso.'
    : status === 422
      ? 'Revisa los datos ingresados y las reglas de validación.'
      : ''
  return `HTTP ${status} (${code}): ${message}${hint ? ` ${hint}` : ''}`
}

const fetchAnalytics = async () => {
  if (!selectedCourseId.value) {
    analytics.value = null
    aiSummary.value = null
    return
  }
  const requestId = ++analyticsRequestId.value
  analyticsLoading.value = true
  pageError.value = ''
  analytics.value = null
  aiSummary.value = null
  aiSummaryError.value = ''
  try {
    const data = await request<CourseAnalytics>(`/api/v1/courses/${encodeURIComponent(selectedCourseId.value)}/analytics`)
    if (requestId === analyticsRequestId.value) analytics.value = data
  } catch (err) {
    if (requestId === analyticsRequestId.value) {
      playError()
      pageError.value = formatApiError(err)
    }
  } finally {
    if (requestId === analyticsRequestId.value) analyticsLoading.value = false
  }
}

const fetchAiSummary = async (refresh = false) => {
  if (!selectedCourseId.value) return
  aiSummaryLoading.value = true
  aiSummaryError.value = ''
  try {
    const suffix = refresh ? '?refresh=true' : ''
    aiSummary.value = await request<GroupAiSummary>(
      `/api/v1/courses/${encodeURIComponent(selectedCourseId.value)}/ai-summary${suffix}`
    )
    playSuccess()
  } catch (err) {
    playError()
    aiSummaryError.value = extractApiError(err).message
  } finally {
    aiSummaryLoading.value = false
  }
}

const csvCell = (value: string | number | null) => {
  const text = value === null ? '' : String(value)
  return `"${text.replaceAll('"', '""')}"`
}

const exportStudentsCsv = () => {
  if (!analytics.value) return
  const headers = [
    'Estudiante',
    'Intentos',
    'Ultima calificacion',
    'Mejor calificacion',
    'Dominio promedio',
    'Tema mas debil',
    'Refuerzos abiertos'
  ]
  const rows = analytics.value.students.map((s) => [
    csvCell(s.student_name || s.student_uid),
    csvCell(s.attempts_count),
    csvCell(s.last_score),
    csvCell(s.best_score),
    csvCell(s.average_mastery),
    csvCell(s.weakest_topic || ''),
    csvCell(s.open_recommendations)
  ].join(','))
  const csv = [headers.join(','), ...rows].join('\n')
  const blob = new Blob([`\uFEFF${csv}`], { type: 'text/csv;charset=utf-8;' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = `analitica-${analytics.value.course.code || analytics.value.course.id}.csv`
  link.click()
  URL.revokeObjectURL(url)
}

const fetchCourses = async () => {
  coursesLoading.value = true
  pageError.value = ''
  try {
    courses.value = await request<Course[]>('/api/v1/courses')
    if (!courses.value.some((course) => course.id === selectedCourseId.value)) {
      selectedCourseId.value = courses.value[0]?.id ?? ''
    }
    if (selectedCourseId.value) await fetchAnalytics()
  } catch (err) {
    playError()
    pageError.value = formatApiError(err)
  } finally {
    coursesLoading.value = false
  }
}

const onCourseChange = async () => {
  playClick()
  await fetchAnalytics()
}

const openRecommendationForm = (student: StudentAnalytics) => {
  playPop()
  recommendationStudent.value = student
  formError.value = ''
  recommendationForm.topic = student.weakest_topic || analytics.value?.course.topics[0] || ''
  recommendationForm.activity_title = ''
  recommendationForm.activity_description = ''
  recommendationForm.recommended_level = 2
  recommendationForm.note = ''
}

const closeRecommendationForm = () => {
  if (submittingRecommendation.value) return
  playClick()
  recommendationStudent.value = null
  formError.value = ''
}

const assignRecommendation = async () => {
  if (!recommendationStudent.value || !selectedCourseId.value) return
  formError.value = ''
  submittingRecommendation.value = true
  try {
    await request(`/api/v1/courses/${encodeURIComponent(selectedCourseId.value)}/recommendations`, {
      method: 'POST',
      body: {
        student_uid: recommendationStudent.value.student_uid,
        topic: recommendationForm.topic,
        activity_title: recommendationForm.activity_title.trim(),
        activity_description: recommendationForm.activity_description.trim(),
        recommended_level: recommendationForm.recommended_level,
        note: recommendationForm.note.trim() || null
      }
    })
    const studentName = recommendationStudent.value.student_name || recommendationStudent.value.student_uid
    playSuccess()
    pushNotification({
      tone: 'success',
      title: 'Refuerzo asignado',
      reason: `${recommendationForm.activity_title.trim()} · ${studentName}`,
      to: '/teacher/analytics'
    })
    recommendationStudent.value = null
    void refreshNotifications()
    await fetchAnalytics()
  } catch (err) {
    playError()
    formError.value = formatApiError(err)
  } finally {
    submittingRecommendation.value = false
  }
}

onMounted(fetchCourses)
</script>
