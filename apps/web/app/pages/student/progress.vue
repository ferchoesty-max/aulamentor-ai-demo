<template>
  <div class="space-y-6">
    <!-- Cabecera + selector de curso -->
    <div class="flex flex-col gap-3 sm:flex-row sm:items-end justify-between am-fade-up">
      <div>
        <h1 class="text-3xl font-extrabold text-[#333333] tracking-tight">
          Mi <span class="text-[#005bbd]">progreso</span>
        </h1>
        <p class="text-sm font-medium text-[#003770]/80 mt-1">
          Consulta tu dominio por tema, historial de intentos y actividades recomendadas.
        </p>
      </div>
      <select
        v-if="courses.length"
        v-model="selectedCourseId"
        aria-label="Seleccionar curso para ver progreso"
        class="am-input-pill w-full sm:w-80 px-4 py-2.5 text-sm font-medium text-[#333333] bg-white"
        @change="onCourseSelect"
      >
        <option v-for="item in courses" :key="item.id" :value="item.id">{{ item.code }} · {{ item.title }}</option>
      </select>
    </div>

    <div v-if="pageError" class="cb-card border-l-8 border-[#f00717] p-4">
      <div class="flex items-center gap-2">
        <span v-if="pageError.status" class="px-2.5 py-0.5 rounded-full bg-[#f00717] text-white font-mono text-xs font-bold">
          HTTP {{ pageError.status }}
        </span>
        <span class="font-bold text-sm text-[#333333]">{{ pageError.code }}</span>
      </div>
      <p class="mt-1 text-sm text-[#686869]">{{ pageError.message }}</p>
    </div>

    <div v-if="loadingCourses" class="cb-card flex justify-center p-12">
      <span class="loading loading-spinner loading-lg text-[#007afc]"></span>
    </div>

    <div v-else-if="courses.length === 0" class="cb-card space-y-4 p-8 text-center">
      <p class="text-sm text-[#686869]">Aún no tienes cursos inscritos para consultar el progreso.</p>
      <NuxtLink to="/student/courses" class="am-btn-cta px-5 py-2 text-sm">Explorar cursos</NuxtLink>
    </div>

    <template v-else>
      <div v-if="loadingProgress" class="cb-card flex justify-center p-10">
        <span class="loading loading-spinner loading-lg text-[#007afc]"></span>
      </div>

      <template v-else-if="selectedCourse">
        <!-- Dominio por tema -->
        <section class="space-y-3 am-fade-up am-delay-1">
          <h2 class="text-lg font-bold text-[#333333]">Dominio por tema</h2>
          <div class="grid gap-4 md:grid-cols-2">
            <article v-for="topic in selectedCourse.topics" :key="topic" class="cb-card am-card-hover space-y-3 p-5">
              <div class="flex items-center justify-between gap-2">
                <h3 class="font-bold text-[#333333]">{{ topic }}</h3>
                <span
                  v-if="profileForTopic(topic)"
                  class="inline-flex items-center px-3 py-1 rounded-full text-xs font-semibold text-white"
                  :class="masteryBadgeClass(profileForTopic(topic)!.level)"
                >
                  {{ masteryLabel(profileForTopic(topic)!.level) }}
                </span>
                <span v-else class="am-chip-muted">Sin evaluar</span>
              </div>
              <div class="flex items-center gap-3">
                <div class="flex-1 h-2.5 rounded-full bg-[#e6e7e9] overflow-hidden">
                  <div
                    class="h-full rounded-full transition-all duration-500 ease-out"
                    :class="profileForTopic(topic) ? masteryBarClass(profileForTopic(topic)!.level) : 'bg-[#007afc]'"
                    :style="{ width: `${profileForTopic(topic)?.mastery_score || 0}%` }"
                  ></div>
                </div>
                <span class="w-12 text-right text-sm font-bold text-[#333333]">
                  {{ profileForTopic(topic) ? `${profileForTopic(topic)!.mastery_score}%` : '—' }}
                </span>
              </div>
              <p v-if="profileForTopic(topic)" class="text-xs text-[#686869]">
                {{ profileForTopic(topic)!.total_attempts }} intentos · última actualización
                {{ formatDate(profileForTopic(topic)!.updated_at) }}
              </p>
              <p v-else class="text-xs text-[#686869]">Presenta el examen para obtener tu primer resultado.</p>
              <button
                v-if="!profileForTopic(topic) || profileForTopic(topic)!.mastery_score < 85"
                type="button"
                class="min-h-[44px] w-full sm:w-auto inline-flex items-center justify-center gap-2 rounded-full border border-[#007afc]/35 bg-[#007afc]/8 px-4 py-2 text-xs font-bold text-[#005bbd] hover:bg-[#007afc]/15 transition-colors cursor-pointer disabled:opacity-60"
                :disabled="loadingPracticeTopic === topic"
                @click="startPractice(topic)"
              >
                <span v-if="loadingPracticeTopic === topic" class="loading loading-spinner loading-xs"></span>
                <span>Practicar tema (3 preguntas)</span>
              </button>
            </article>
          </div>
        </section>

        <!-- Recomendaciones estilo tarjetas de notificación Figma -->
        <section class="space-y-3 am-fade-up am-delay-2">
          <h2 class="text-lg font-bold text-[#333333]">Recomendaciones de refuerzo</h2>
          <div v-if="recommendations.length === 0" class="cb-card p-6 text-sm text-[#686869]">
            Todavía no hay recomendaciones. Presenta el examen para que el sistema adapte las actividades a tu resultado.
          </div>
          <article
            v-for="recommendation in recommendations"
            :key="recommendation.id"
            class="cb-card am-card-hover overflow-hidden flex items-stretch"
          >
            <div class="w-3 shrink-0" :class="recommendationAccentClass(recommendation.status)"></div>
            <div class="flex-1 p-5 space-y-3">
              <div class="flex flex-wrap items-center justify-between gap-2">
                <div class="flex flex-wrap items-center gap-2">
                  <span class="px-3 py-1 rounded-full text-xs font-semibold bg-[#005bbd] text-white">
                    {{ recommendation.topic }}
                  </span>
                  <span class="am-chip-muted">Nivel {{ recommendation.recommended_level }}</span>
                </div>
                <span
                  class="inline-flex items-center px-3 py-1 rounded-full text-xs font-semibold text-white"
                  :class="recommendationStatusClass(recommendation.status)"
                >
                  {{ recommendationStatusLabel(recommendation.status) }}
                </span>
              </div>
              <h3 class="font-bold text-base text-[#333333]">{{ recommendation.activity_title }}</h3>
              <p class="text-sm text-[#333333]">{{ recommendation.activity_description }}</p>
              <p class="rounded-[14px] bg-[#f4f7fe] p-3.5 text-sm text-[#003770] font-medium">
                {{ recommendation.explanation }}
              </p>
              <div class="flex flex-wrap items-center gap-2.5">
                <button
                  v-if="nextStatus(recommendation.status)"
                  type="button"
                  class="am-btn-cta min-h-[44px] px-4 py-2 text-xs"
                  :disabled="updatingRecommendationId === recommendation.id"
                  @click="advanceRecommendation(recommendation)"
                >
                  <span v-if="updatingRecommendationId === recommendation.id" class="loading loading-spinner loading-xs"></span>
                  {{ recommendation.status === 'pending' ? 'Marcar en progreso' : 'Marcar completada' }}
                </button>
                <button
                  type="button"
                  class="min-h-[44px] inline-flex items-center gap-2 rounded-full border border-[#003770]/25 bg-white px-4 py-2 text-xs font-bold text-[#003770] hover:bg-[#f4f7fe] transition-colors cursor-pointer disabled:opacity-60"
                  :disabled="loadingFeedbackId === recommendation.id"
                  @click="requestFeedback(recommendation)"
                >
                  <span v-if="loadingFeedbackId === recommendation.id" class="loading loading-spinner loading-xs"></span>
                  <span>Explícame esto</span>
                </button>
              </div>
              <div
                v-if="feedbackByRec[recommendation.id]"
                class="rounded-[14px] border border-[#007afc]/25 bg-[#eef5ff] p-4 space-y-2"
              >
                <div class="flex flex-wrap items-center gap-2">
                  <span
                    class="px-2.5 py-0.5 rounded-full text-[11px] font-bold"
                    :class="feedbackByRec[recommendation.id]!.source === 'ai' ? 'bg-[#005bbd] text-white' : 'bg-[#003770] text-white'"
                  >
                    {{ feedbackByRec[recommendation.id]!.source === 'ai' ? 'IA' : 'Automático' }}
                  </span>
                  <span class="text-xs text-[#475569]">{{ feedbackByRec[recommendation.id]!.note }}</span>
                </div>
                <p class="text-sm text-[#1e293b] leading-relaxed">{{ feedbackByRec[recommendation.id]!.feedback }}</p>
              </div>
            </div>
          </article>
        </section>

        <!-- Modal de práctica (3 preguntas) -->
        <div
          v-if="activePracticeSet"
          class="fixed inset-0 z-50 flex items-center justify-center overflow-y-auto bg-[#003770]/60 p-3 sm:p-6"
          @click.self="closePracticeModal"
        >
          <section
            role="dialog"
            aria-modal="true"
            aria-labelledby="practice-modal-title"
            class="my-auto w-full max-w-2xl rounded-[20px] border border-[#e6e7e9] bg-white p-5 sm:p-7 shadow-[0_18px_45px_rgba(0,55,112,0.28)] space-y-5 max-h-[90vh] overflow-y-auto"
          >
            <div class="flex items-start justify-between gap-3">
              <div>
                <span class="px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-[#003770] text-white">
                  {{ activePracticeSet.source === 'ai' ? 'IA' : 'Automático · Banco' }}
                </span>
                <h2 id="practice-modal-title" class="mt-2 text-xl font-extrabold text-[#333333]">
                  Práctica rápida: {{ activePracticeSet.topic }}
                </h2>
                <p class="text-xs text-[#475569] mt-1">
                  Estas preguntas no alteran tu calificación ni tu índice de dominio oficial.
                </p>
              </div>
              <button
                type="button"
                aria-label="Cerrar práctica"
                class="min-h-[44px] min-w-[44px] rounded-full text-xl font-bold text-[#475569] hover:bg-[#f4f7fe] cursor-pointer"
                @click="closePracticeModal"
              >
                ×
              </button>
            </div>

            <div v-if="practiceResult" class="rounded-[16px] bg-[#f4f7fe] border border-[#007afc]/25 p-4 space-y-1">
              <p class="text-base font-extrabold text-[#003770]">
                Resultado: {{ practiceResult.correct_count }}/{{ practiceResult.total_questions }} ({{ practiceResult.score }}%)
              </p>
              <p class="text-xs text-[#475569]">Tu dominio oficial no cambió porque esta actividad es solo práctica.</p>
            </div>

            <div class="space-y-4">
              <fieldset
                v-for="(q, qIdx) in activePracticeSet.questions"
                :key="q.id"
                class="rounded-[16px] border border-[#e6e7e9] p-4 space-y-2.5"
              >
                <legend class="px-1 text-sm font-bold text-[#333333]">
                  {{ qIdx + 1 }}. {{ q.statement }}
                </legend>
                <label
                  v-for="(opt, optIdx) in q.options"
                  :key="optIdx"
                  class="flex items-start gap-2.5 rounded-[12px] border px-3 py-2.5 text-sm cursor-pointer transition-colors"
                  :class="practiceAnswers[q.id] === optIdx ? 'border-[#007afc] bg-[#eef5ff] text-[#003770]' : 'border-[#e6e7e9] text-[#333333] hover:bg-[#f8fafc]'"
                >
                  <input
                    v-model="practiceAnswers[q.id]"
                    type="radio"
                    :name="q.id"
                    :value="optIdx"
                    :disabled="Boolean(practiceResult)"
                    class="mt-1"
                  />
                  <span>{{ opt }}</span>
                </label>
                <p
                  v-if="practiceFeedbackFor(q.id)"
                  class="text-xs font-medium rounded-[10px] p-2.5"
                  :class="practiceFeedbackFor(q.id)!.is_correct ? 'bg-[#01b574]/15 text-[#087a51]' : 'bg-[#f00717]/10 text-[#b4232d]'"
                >
                  {{ practiceFeedbackFor(q.id)!.is_correct ? 'Correcta: ' : 'Para repasar: ' }}
                  {{ practiceFeedbackFor(q.id)!.explanation }}
                </p>
              </fieldset>
            </div>

            <div class="flex flex-wrap items-center justify-end gap-2.5 pt-2">
              <button
                type="button"
                class="min-h-[44px] rounded-full border border-[#e6e7e9] px-5 py-2 text-sm font-semibold text-[#333333] hover:bg-[#f4f7fe] cursor-pointer"
                @click="closePracticeModal"
              >
                {{ practiceResult ? 'Cerrar' : 'Cancelar' }}
              </button>
              <button
                v-if="!practiceResult"
                type="button"
                class="am-btn-cta min-h-[44px] px-6 py-2 text-sm"
                :disabled="submittingPractice || !allPracticeAnswered"
                @click="submitPractice"
              >
                <span v-if="submittingPractice" class="loading loading-spinner loading-xs"></span>
                <span>Revisar respuestas</span>
              </button>
            </div>
          </section>
        </div>

        <!-- Historial de intentos con tabla azul Figma -->
        <section class="space-y-3 am-fade-up am-delay-3">
          <h2 class="text-lg font-bold text-[#333333]">Historial de intentos</h2>
          <div v-if="attempts.length === 0" class="cb-card p-6 text-sm text-[#686869]">
            Aún no has presentado evaluaciones en este curso.
          </div>
          <div v-else class="am-table-card">
            <div class="overflow-x-auto">
              <table class="w-full text-left border-collapse">
                <thead>
                  <tr class="am-table-head text-sm font-semibold">
                    <th class="py-3.5 px-5">Fecha</th>
                    <th class="py-3.5 px-4">Intento</th>
                    <th class="py-3.5 px-4">Calificación</th>
                    <th class="py-3.5 px-5">Aciertos</th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-[#e6e7e9] text-sm">
                  <tr v-for="attempt in attempts" :key="attempt.id" class="hover:bg-[#f4f7fe]/70 transition-colors">
                    <td class="py-3.5 px-5 whitespace-nowrap">
                      <span class="am-chip-muted">{{ formatDate(attempt.submitted_at) }}</span>
                    </td>
                    <td class="py-3.5 px-4 whitespace-nowrap">
                      <span class="am-chip font-semibold">#{{ attempt.attempt_number }}</span>
                    </td>
                    <td class="py-3.5 px-4 whitespace-nowrap font-bold text-[#005bbd]">
                      {{ attempt.score }}%
                    </td>
                    <td class="py-3.5 px-5 whitespace-nowrap">
                      <span class="am-chip">{{ attempt.correct_count }}/{{ attempt.total_questions }}</span>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </section>
      </template>
    </template>
  </div>
</template>

<script setup lang="ts">
type MasteryLevel = 'requiere_refuerzo' | 'en_progreso' | 'dominado'
type RecommendationStatus = 'pending' | 'in_progress' | 'completed'

interface StudentCourse {
  id: string
  title: string
  code: string
  topics: string[]
  enrollment_status?: string | null
}

interface MasteryProfile {
  topic: string
  mastery_score: number
  level: MasteryLevel
  total_attempts: number
  updated_at: string
}

interface StudentAttempt {
  id: string
  attempt_number: number
  score: number
  correct_count: number
  total_questions: number
  submitted_at: string
}

interface Recommendation {
  id: string
  topic: string
  recommended_level: number
  activity_title: string
  activity_description: string
  explanation: string
  status: RecommendationStatus
}

interface RecommendationFeedback {
  id: string
  feedback: string
  source: 'ai' | 'adaptive'
  ai_available: boolean
  note: string
}

interface PracticeQuestion {
  id: string
  statement: string
  options: string[]
  difficulty: number
}

interface PracticeSet {
  id: string
  topic: string
  source: 'ai' | 'bank'
  questions: PracticeQuestion[]
}

interface PracticeResultItem {
  question_id: string
  correct_index: number
  is_correct: boolean
  explanation: string
}

interface PracticeResult {
  correct_count: number
  total_questions: number
  score: number
  results: PracticeResultItem[]
}

const { request } = useApi()
const { playClick, playSuccess, playError } = useUiSound()
const { pushNotification, refreshNotifications } = useNotifications()
const courses = ref<StudentCourse[]>([])
const selectedCourseId = ref('')
const masteryProfiles = ref<MasteryProfile[]>([])
const attempts = ref<StudentAttempt[]>([])
const recommendations = ref<Recommendation[]>([])
const loadingCourses = ref(true)
const loadingProgress = ref(false)
const updatingRecommendationId = ref<string | null>(null)
const loadingFeedbackId = ref<string | null>(null)
const feedbackByRec = ref<Record<string, RecommendationFeedback>>({})
const loadingPracticeTopic = ref<string | null>(null)
const activePracticeSet = ref<PracticeSet | null>(null)
const practiceAnswers = ref<Record<string, number>>({})
const submittingPractice = ref(false)
const practiceResult = ref<PracticeResult | null>(null)
const pageError = ref<{ status: number; code: string; message: string } | null>(null)
const selectedCourse = computed(() => courses.value.find((item) => item.id === selectedCourseId.value))
const allPracticeAnswered = computed(() => {
  if (!activePracticeSet.value) return false
  return activePracticeSet.value.questions.every((q) => typeof practiceAnswers.value[q.id] === 'number')
})

const fetchProgress = async () => {
  if (!selectedCourseId.value) return
  loadingProgress.value = true
  pageError.value = null
  masteryProfiles.value = []
  attempts.value = []
  recommendations.value = []
  try {
    const courseId = encodeURIComponent(selectedCourseId.value)
    masteryProfiles.value = await request<MasteryProfile[]>(`/api/v1/mastery/${courseId}`)
    attempts.value = await request<StudentAttempt[]>(`/api/v1/attempts?course_id=${courseId}`)
    recommendations.value = await request<Recommendation[]>(`/api/v1/recommendations?course_id=${courseId}`)
  } catch (err) {
    pageError.value = extractApiError(err)
  } finally {
    loadingProgress.value = false
  }
}

const fetchCourses = async () => {
  loadingCourses.value = true
  pageError.value = null
  try {
    const allCourses = await request<StudentCourse[]>('/api/v1/courses')
    courses.value = allCourses.filter((item) => item.enrollment_status === 'enrolled' || item.enrollment_status === 'completed')
    if (!courses.value.some((item) => item.id === selectedCourseId.value)) {
      selectedCourseId.value = courses.value[0]?.id || ''
    }
    if (selectedCourseId.value) await fetchProgress()
  } catch (err) {
    pageError.value = extractApiError(err)
  } finally {
    loadingCourses.value = false
  }
}

const profileForTopic = (topic: string) => masteryProfiles.value.find((profile) => profile.topic === topic)

const masteryLabel = (level: MasteryLevel) => ({
  requiere_refuerzo: 'Requiere refuerzo',
  en_progreso: 'En progreso',
  dominado: 'Dominado'
}[level])

const masteryBadgeClass = (level: MasteryLevel) => ({
  requiere_refuerzo: 'bg-[#f00717]',
  en_progreso: 'bg-[#ffb547]',
  dominado: 'bg-[#01b574]'
}[level])

const masteryBarClass = (level: MasteryLevel) => ({
  requiere_refuerzo: 'bg-[#f00717]',
  en_progreso: 'bg-[#ffb547]',
  dominado: 'bg-[#01b574]'
}[level])

const recommendationStatusLabel = (status: RecommendationStatus) => ({
  pending: 'Pendiente',
  in_progress: 'En progreso',
  completed: 'Completada'
}[status])

const recommendationStatusClass = (status: RecommendationStatus) => ({
  pending: 'bg-[#ffb547]',
  in_progress: 'bg-[#007afc]',
  completed: 'bg-[#01b574]'
}[status])

const recommendationAccentClass = (status: RecommendationStatus) => ({
  pending: 'bg-[#ffb547]',
  in_progress: 'bg-[#007afc]',
  completed: 'bg-[#01b574]'
}[status])

const nextStatus = (status: RecommendationStatus): RecommendationStatus | null => {
  if (status === 'pending') return 'in_progress'
  if (status === 'in_progress') return 'completed'
  return null
}

const onCourseSelect = async () => {
  playClick()
  await fetchProgress()
}

const advanceRecommendation = async (recommendation: Recommendation) => {
  const status = nextStatus(recommendation.status)
  if (!status) return
  pageError.value = null
  updatingRecommendationId.value = recommendation.id
  try {
    const updated = await request<Recommendation>(`/api/v1/recommendations/${recommendation.id}/status`, {
      method: 'PATCH',
      body: { status }
    })
    recommendations.value = recommendations.value.map((item) => item.id === recommendation.id ? updated : item)
    playSuccess()
    pushNotification({
      tone: status === 'completed' ? 'success' : 'info',
      title: status === 'completed' ? 'Actividad completada' : 'Actividad en progreso',
      reason: `${recommendation.topic}: ${recommendation.activity_title}`,
      to: '/student/progress'
    })
    void refreshNotifications()
  } catch (err) {
    playError()
    pageError.value = extractApiError(err)
  } finally {
    updatingRecommendationId.value = null
  }
}

const requestFeedback = async (recommendation: Recommendation) => {
  pageError.value = null
  loadingFeedbackId.value = recommendation.id
  try {
    const data = await request<RecommendationFeedback>(`/api/v1/recommendations/${recommendation.id}/feedback`, {
      method: 'POST'
    })
    feedbackByRec.value = { ...feedbackByRec.value, [recommendation.id]: data }
    playSuccess()
  } catch (err) {
    playError()
    pageError.value = extractApiError(err)
  } finally {
    loadingFeedbackId.value = null
  }
}

const startPractice = async (topic: string) => {
  if (!selectedCourseId.value) return
  pageError.value = null
  loadingPracticeTopic.value = topic
  try {
    const set = await request<PracticeSet>('/api/v1/practice-sets', {
      method: 'POST',
      body: { course_id: selectedCourseId.value, topic }
    })
    activePracticeSet.value = set
    practiceAnswers.value = {}
    practiceResult.value = null
    playClick()
  } catch (err) {
    playError()
    pageError.value = extractApiError(err)
  } finally {
    loadingPracticeTopic.value = null
  }
}

const submitPractice = async () => {
  if (!activePracticeSet.value) return
  pageError.value = null
  submittingPractice.value = true
  try {
    const answers = activePracticeSet.value.questions.map((q) => ({
      question_id: q.id,
      selected_index: practiceAnswers.value[q.id] ?? 0
    }))
    practiceResult.value = await request<PracticeResult>(`/api/v1/practice-sets/${activePracticeSet.value.id}/answers`, {
      method: 'POST',
      body: { answers }
    })
    playSuccess()
  } catch (err) {
    playError()
    pageError.value = extractApiError(err)
  } finally {
    submittingPractice.value = false
  }
}

const closePracticeModal = () => {
  activePracticeSet.value = null
  practiceAnswers.value = {}
  practiceResult.value = null
}

const practiceFeedbackFor = (questionId: string) => {
  return practiceResult.value?.results.find((item) => item.question_id === questionId)
}

const onPracticeKeydown = (e: KeyboardEvent) => {
  if (e.key === 'Escape' && activePracticeSet.value) closePracticeModal()
}

const formatDate = (value: string) => {
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString()
}

onMounted(() => {
  window.addEventListener('keydown', onPracticeKeydown)
  void fetchCourses()
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', onPracticeKeydown)
})
</script>
