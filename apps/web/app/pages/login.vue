<template>
  <div class="relative min-h-screen overflow-hidden bg-[#f4f7fe] flex flex-col justify-between p-4 md:p-8">
    <!-- Subtle ambient background accents (no sidebar before login) -->
    <div
      aria-hidden="true"
      class="am-ambient-blob pointer-events-none absolute -top-28 -left-24 h-80 w-80 rounded-full bg-[#007afc]/10 blur-3xl"
    ></div>
    <div
      aria-hidden="true"
      class="am-ambient-blob pointer-events-none absolute -bottom-32 -right-24 h-96 w-96 rounded-full bg-[#003770]/10 blur-3xl"
      style="animation-delay: 2.2s"
    ></div>

    <!-- Top Bar: Brand + Sound Toggle + Figma Pill Mode Switchers -->
    <header class="relative z-10 flex flex-wrap items-center justify-between gap-4 max-w-5xl w-full mx-auto am-fade-up">
      <div class="flex items-center gap-3">
        <svg width="22" height="36" viewBox="0 0 24 44" fill="none" aria-hidden="true" class="shrink-0">
          <rect x="0" y="3" width="6" height="38" rx="1.5" fill="#E30613" />
          <rect x="9" y="0" width="6" height="41" rx="1.5" fill="#E30613" />
          <rect x="18" y="6" width="6" height="35" rx="1.5" fill="#E30613" />
        </svg>
        <div class="leading-tight">
          <span class="block font-extrabold text-xl tracking-tight text-[#003770]">AulaMentor AI</span>
          <span class="block text-[11px] font-semibold text-[#686869]">Aprendizaje adaptativo</span>
        </div>
      </div>

      <div class="flex items-center gap-2.5">
        <button
          type="button"
          :aria-label="soundEnabled ? 'Silenciar efectos de sonido' : 'Activar efectos de sonido'"
          :title="soundEnabled ? 'Sonidos activados' : 'Sonidos silenciados'"
          class="h-10 w-10 rounded-full bg-white text-[#003770] flex items-center justify-center shadow-[0_4px_6px_rgba(0,0,0,0.07)] hover:bg-[#e6e7e9]/60 transition-all active:scale-95 cursor-pointer"
          @click="toggleSound"
        >
          <svg v-if="soundEnabled" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="currentColor" class="w-5 h-5" aria-hidden="true">
            <path d="M13.5 4.06c0-1.336-1.616-2.005-2.56-1.06l-4.5 4.5H4.508c-1.141 0-2.318.664-2.66 1.905A9.76 9.76 0 0 0 1.5 12c0 .898.121 1.768.35 2.595.341 1.24 1.518 1.905 2.659 1.905h1.93l4.5 4.5c.945.945 2.561.276 2.561-1.06V4.06ZM18.584 5.106a.75.75 0 0 1 1.06 0c3.808 3.807 3.808 9.98 0 13.788a.75.75 0 0 1-1.06-1.06 8.25 8.25 0 0 0 0-11.668.75.75 0 0 1 0-1.06Z" />
            <path d="M15.932 7.757a.75.75 0 0 1 1.061 0 6 6 0 0 1 0 8.486.75.75 0 0 1-1.06-1.061 4.5 4.5 0 0 0 0-6.364.75.75 0 0 1 0-1.06Z" />
          </svg>
          <svg v-else xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="currentColor" class="w-5 h-5 text-[#686869]" aria-hidden="true">
            <path d="M13.5 4.06c0-1.336-1.616-2.005-2.56-1.06l-4.5 4.5H4.508c-1.141 0-2.318.664-2.66 1.905A9.76 9.76 0 0 0 1.5 12c0 .898.121 1.768.35 2.595.341 1.24 1.518 1.905 2.659 1.905h1.93l4.5 4.5c.945.945 2.561.276 2.561-1.06V4.06ZM17.78 9.22a.75.75 0 1 0-1.06 1.06L18.44 12l-1.72 1.72a.75.75 0 1 0 1.06 1.06l1.72-1.72 1.72 1.72a.75.75 0 1 0 1.06-1.06L20.56 12l1.72-1.72a.75.75 0 1 0-1.06-1.06l-1.72 1.72-1.72-1.72Z" />
          </svg>
        </button>

        <button
          type="button"
          class="px-4 py-2.5 rounded-[20px] text-sm font-semibold transition-all active:scale-[0.97] cursor-pointer shadow-[0_4px_6px_rgba(0,0,0,0.08)]"
          :class="mode === 'register' ? 'bg-[#007afc] text-white' : 'bg-white text-[#333333] hover:bg-white/90'"
          @click="switchMode('register')"
        >
          Registrarse
        </button>
        <button
          type="button"
          class="px-4 py-2.5 rounded-[20px] text-sm font-semibold transition-all active:scale-[0.97] cursor-pointer shadow-[0_4px_6px_rgba(0,0,0,0.08)]"
          :class="mode === 'login' ? 'bg-[#007afc] text-white' : 'bg-white text-[#333333] hover:bg-white/90'"
          @click="switchMode('login')"
        >
          Iniciar sesión
        </button>
      </div>
    </header>

    <!-- Centered Figma Modal Card -->
    <main class="relative z-10 flex-1 flex flex-col items-center justify-center py-8">
      <div class="text-center mb-6 max-w-xl px-2 am-fade-up am-delay-1">
        <h1 class="text-3xl md:text-4xl font-extrabold text-[#333333] tracking-tight">
          ¿Qué curso te gustaría
          <span class="text-[#005bbd]">aprender</span>?
        </h1>
        <p class="text-sm md:text-base font-medium text-[#003770]/80 mt-2">
          Ingresa con tu cuenta institucional para gestionar bancos de preguntas o resolver evaluaciones diagnósticas.
        </p>
      </div>

      <div
        class="w-full bg-white rounded-[20px] border border-[#e6e7e9] shadow-[0_16px_40px_rgba(0,55,112,0.10)] p-6 md:p-8 space-y-6 transition-all duration-300 am-fade-up am-delay-2"
        :class="mode === 'register' ? 'max-w-2xl' : 'max-w-md'"
      >
        <div class="text-center space-y-1">
          <h2 class="text-xl font-bold text-[#333333]">
            {{ mode === 'login' ? '¡Hola, nos alegra verte!' : 'Registrarse' }}
          </h2>
          <p class="text-xs text-[#686869]">
            {{ mode === 'login' ? 'Accede a tu panel de docente o estudiante.' : 'Crea tu cuenta para comenzar en AulaMentor AI.' }}
          </p>
        </div>

        <Transition name="am-pop">
          <div v-if="errorMsg" class="rounded-[16px] bg-[#f00717]/10 border border-[#f00717]/30 px-4 py-3 text-sm text-[#f00717] font-medium">
            {{ errorMsg }}
          </div>
        </Transition>

        <form class="space-y-4" @submit.prevent="handleSubmit">
          <div class="grid gap-4" :class="mode === 'register' ? 'grid-cols-1 md:grid-cols-2' : 'grid-cols-1'">
            <div v-if="mode === 'register'" class="space-y-1.5">
              <label for="display-name" class="block text-sm font-semibold text-[#333333]">Nombre completo</label>
              <input
                id="display-name"
                v-model="displayName"
                type="text"
                required
                placeholder="Ej. María Paula"
                class="am-input-pill w-full px-4 py-3 text-sm text-[#333333] placeholder:text-[#686869]/70"
              />
            </div>

            <div class="space-y-1.5">
              <label for="auth-email" class="block text-sm font-semibold text-[#333333]">Correo institucional</label>
              <input
                id="auth-email"
                v-model="email"
                type="email"
                required
                placeholder="usuario@aulamentor.test"
                class="am-input-pill w-full px-4 py-3 text-sm text-[#333333] placeholder:text-[#686869]/70"
              />
            </div>

            <div class="space-y-1.5">
              <label for="auth-password" class="block text-sm font-semibold text-[#333333]">Contraseña</label>
              <input
                id="auth-password"
                v-model="password"
                type="password"
                required
                minlength="6"
                placeholder="••••••••"
                class="am-input-pill w-full px-4 py-3 text-sm text-[#333333] placeholder:text-[#686869]/70"
              />
            </div>

            <div v-if="mode === 'register'" class="space-y-1.5">
              <label for="teacher-invite" class="block text-sm font-semibold text-[#333333]">Código de invitación docente (opcional)</label>
              <input
                id="teacher-invite"
                v-model="inviteCode"
                type="text"
                autocomplete="off"
                placeholder="Déjalo vacío para cuenta de estudiante"
                class="am-input-pill w-full px-4 py-3 text-sm text-[#333333] placeholder:text-[#686869]/70"
              />
            </div>
          </div>

          <div class="pt-2 flex flex-col items-center gap-3">
            <button
              type="submit"
              class="am-btn-cta w-full py-3 px-6 text-sm"
              :disabled="authStore.loading"
            >
              <span v-if="authStore.loading" class="loading loading-spinner loading-sm"></span>
              <span>{{ mode === 'login' ? 'Iniciar sesión' : 'Registrarse' }}</span>
              <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="currentColor" class="w-4 h-4" aria-hidden="true">
                <path fill-rule="evenodd" d="M16.72 7.72a.75.75 0 0 1 1.06 0l3.75 3.75a.75.75 0 0 1 0 1.06l-3.75 3.75a.75.75 0 1 1-1.06-1.06l2.47-2.47H3a.75.75 0 0 1 0-1.5h16.19l-2.47-2.47a.75.75 0 0 1 0-1.06Z" clip-rule="evenodd" />
              </svg>
            </button>

            <button
              type="button"
              class="w-full min-h-[44px] py-2.5 px-6 rounded-[20px] bg-[#f4f7fe] text-[#333333] text-sm font-semibold hover:bg-[#e6e7e9] transition-all active:scale-[0.98] cursor-pointer"
              @click="switchMode(mode === 'login' ? 'register' : 'login')"
            >
              {{ mode === 'login' ? '¿No tienes cuenta? Regístrate' : 'Volver a Iniciar sesión' }}
            </button>
          </div>
        </form>

        <div v-if="demoEnabled" class="pt-4 border-t border-[#e6e7e9] space-y-2.5">
          <p class="text-xs font-semibold text-[#475569] text-center">
            Acceso rápido de demostración (sin contraseña)
          </p>
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            <button
              type="button"
              :disabled="authStore.loading"
              class="min-h-[44px] px-4 py-2.5 rounded-[16px] border border-[#003770]/25 bg-[#003770]/5 text-[#003770] text-xs font-bold hover:bg-[#003770]/10 transition-colors cursor-pointer disabled:opacity-60"
              @click="handleDemo('student')"
            >
              Probar demo (Estudiante)
            </button>
            <button
              type="button"
              :disabled="authStore.loading"
              class="min-h-[44px] px-4 py-2.5 rounded-[16px] border border-[#007afc]/30 bg-[#007afc]/8 text-[#005bbd] text-xs font-bold hover:bg-[#007afc]/15 transition-colors cursor-pointer disabled:opacity-60"
              @click="handleDemo('teacher')"
            >
              Probar demo (Docente)
            </button>
          </div>
        </div>
      </div>
    </main>

    <footer class="relative z-10 text-center text-xs text-[#475569]">
      AulaMentor AI · Plataforma educativa con Firebase Auth y Firestore
    </footer>
  </div>
</template>

<script setup lang="ts">
const authStore = useAuthStore()
const config = useRuntimeConfig().public
const { soundEnabled, toggleSound, playClick, playSuccess, playError } = useUiSound()

const mode = ref<'login' | 'register'>('login')
const displayName = ref('')
const email = ref('')
const password = ref('')
const inviteCode = ref('')
const errorMsg = ref('')
const demoEnabled = computed(() => String(config.demoMode).toLowerCase() === 'true')

const switchMode = (nextMode: 'login' | 'register') => {
  playClick()
  mode.value = nextMode
  errorMsg.value = ''
}

const redirectByRole = async () => {
  await navigateTo(authStore.isTeacher ? '/teacher/courses' : '/student/courses')
}

const handleDemo = async (role: 'student' | 'teacher') => {
  errorMsg.value = ''
  try {
    await authStore.loginDemo(role)
    playSuccess()
    await redirectByRole()
  } catch (err: unknown) {
    playError()
    errorMsg.value = extractApiError(err).message
  }
}

const handleSubmit = async () => {
  errorMsg.value = ''
  try {
    if (mode.value === 'login') {
      await authStore.loginWithEmail(email.value, password.value)
    } else {
      await authStore.registerWithEmail(email.value, password.value, displayName.value, inviteCode.value)
    }
    playSuccess()
    await redirectByRole()
  } catch (err: unknown) {
    playError()
    errorMsg.value = extractApiError(err).message
  }
}
</script>
