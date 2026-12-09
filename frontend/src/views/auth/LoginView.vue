<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { ArrowLeft } from 'lucide-vue-next'
import { login, register } from '@/api/auth'
import EditorialIllustration from '@/components/EditorialIllustration.vue'
import DemoAccess from '@/features/profile-admin/DemoAccess.vue'
import { resolveSafeRedirect } from '@/router'
import { useAuthStore } from '@/stores/auth'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()

const mode = ref(route.query.mode === 'register' ? 'register' : 'login')
const isLogin = computed(() => mode.value === 'login')
const submitting = ref(false)
const submitError = ref('')

watch(
  () => route.query.mode,
  (val) => {
    mode.value = val === 'register' ? 'register' : 'login'
    submitError.value = ''
  }
)

const loginFormRef = ref(null)
const registerFormRef = ref(null)

const loginForm = reactive({
  username: '',
  password: '',
})

const registerForm = reactive({
  username: '',
  nickname: '',
  phone: '',
  password: '',
  confirmPassword: '',
})

function trimmedLengthValidator(min, max, emptyMsg, rangeMsg) {
  return (_rule, value, callback) => {
    const trimmed = String(value ?? '').trim()
    if (!trimmed) {
      callback(new Error(emptyMsg))
      return
    }
    if (trimmed.length < min || trimmed.length > max) {
      callback(new Error(rangeMsg))
      return
    }
    callback()
  }
}

const usernameRules = [
  {
    required: true,
    validator: trimmedLengthValidator(
      3,
      32,
      '请输入学号或用户名',
      '长度需在 3 至 32 个字符之间'
    ),
    trigger: 'blur',
  },
]

const loginRules = {
  username: usernameRules,
  password: [
    { required: true, message: '请输入密码', trigger: 'blur' },
    { min: 1, max: 64, message: '密码长度需在 1 至 64 个字符之间', trigger: 'blur' },
  ],
}

const registerRules = {
  username: usernameRules,
  nickname: [
    {
      required: true,
      validator: trimmedLengthValidator(1, 20, '请输入昵称', '昵称需在 1 至 20 个字符之间'),
      trigger: 'blur',
    },
  ],
  phone: [
    {
      required: true,
      validator: (_rule, value, callback) => {
        const trimmed = String(value ?? '').trim()
        if (!trimmed) {
          callback(new Error('请输入手机号'))
          return
        }
        if (!/^1[3-9]\d{9}$/.test(trimmed)) {
          callback(new Error('请输入有效的 11 位手机号'))
          return
        }
        callback()
      },
      trigger: 'blur',
    },
  ],
  password: [
    { required: true, message: '请输入密码', trigger: 'blur' },
    { min: 8, max: 64, message: '密码长度需在 8 至 64 个字符之间', trigger: 'blur' },
  ],
  confirmPassword: [
    { required: true, message: '请再次输入密码', trigger: 'blur' },
    {
      validator: (_rule, value, callback) => {
        if (value !== registerForm.password) {
          callback(new Error('两次输入的密码不一致'))
          return
        }
        callback()
      },
      trigger: 'blur',
    },
  ],
}

function extractAuthError(error, isLoginMode) {
  const response = error?.response
  if (!response) {
    return '网络异常，无法连接服务器，请稍后重试'
  }
  const { status, data: resBody } = response
  const code = resBody?.code
  const message = typeof resBody?.message === 'string' ? resBody.message.trim() : ''

  if (status === 401 || code === 'UNAUTHENTICATED') {
    return message || '用户名或密码错误'
  }
  if (status === 403 || code === 'FORBIDDEN') {
    return message || '账号已被封禁或无权限登录'
  }
  if (status === 409 || code === 'CONFLICT') {
    return message || '用户名或手机号已被使用'
  }
  if (status === 422 || code === 'VALIDATION_ERROR') {
    return message && message !== 'Request validation failed'
      ? message
      : '请检查填写的信息是否符合格式要求'
  }
  return message || (isLoginMode ? '登录失败，请稍后重试' : '注册失败，请稍后重试')
}

function switchMode(nextMode) {
  mode.value = nextMode
  submitError.value = ''
  loginFormRef.value?.clearValidate()
  registerFormRef.value?.clearValidate()
}

async function handleSubmit() {
  if (submitting.value) return
  const formRef = isLogin.value ? loginFormRef.value : registerFormRef.value
  if (!formRef) return

  submitError.value = ''
  const valid = await formRef.validate().catch(() => false)
  if (!valid) return

  const currentIsLogin = isLogin.value
  submitting.value = true
  try {
    const authData = currentIsLogin
      ? await login(
          {
            username: loginForm.username.trim(),
            password: loginForm.password,
          },
          { skipErrorToast: true }
        )
      : await register(
          {
            username: registerForm.username.trim(),
            nickname: registerForm.nickname.trim(),
            phone: registerForm.phone.trim(),
            password: registerForm.password,
          },
          { skipErrorToast: true }
        )

    authStore.setAuth(authData)
    ElMessage.success(currentIsLogin ? '登录成功' : '注册成功')
    await router.replace(resolveSafeRedirect(route.query.redirect, authStore.isAdmin))
  } catch (error) {
    submitError.value = extractAuthError(error, currentIsLogin)
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <div class="auth-page">
    <header class="auth-topbar">
      <router-link to="/" class="auth-brand">
        <span class="auth-brand__mark" aria-hidden="true">CAMPUS_</span>
        <span class="auth-brand__divider" aria-hidden="true" />
        <span class="auth-brand__name">校园交易平台</span>
      </router-link>
    </header>

    <main class="auth-main">
      <section class="auth-card">
        <div class="auth-pass-head">
          <div class="auth-pass-head__meta">
            <span class="auth-pass-label">校园通行证</span>
            <span class="auth-pass-mode">{{ isLogin ? '账号登录' : '新用户注册' }}</span>
          </div>
          <EditorialIllustration scene="stamp" :size="58" class="auth-pass-stamp" />
          <span class="auth-pass-notch auth-pass-notch--left" aria-hidden="true" />
          <span class="auth-pass-notch auth-pass-notch--right" aria-hidden="true" />
        </div>

        <div class="auth-card__body">
          <div class="auth-tabs" role="tablist" aria-label="账号操作切换">
            <button
              type="button"
              role="tab"
              :aria-selected="isLogin"
              :class="['auth-tab', { 'is-active': isLogin }]"
              @click="switchMode('login')"
            >
              登录
            </button>
            <button
              type="button"
              role="tab"
              :aria-selected="!isLogin"
              :class="['auth-tab', { 'is-active': !isLogin }]"
              @click="switchMode('register')"
            >
              注册
            </button>
          </div>

          <h1 class="auth-title">{{ isLogin ? '登录校园账号' : '注册校园账号' }}</h1>
          <p class="auth-subtitle">
            {{
              isLogin
                ? '使用学号或用户名登录，与同校师生安全交易'
                : '注册后即可发布闲置、登记失物和发起跑腿'
            }}
          </p>

          <p v-if="route.query.redirect" class="auth-redirect-hint">
            登录后将返回你刚才访问的页面
          </p>

          <DemoAccess />

          <el-alert
            v-if="submitError"
            :title="submitError"
            type="error"
            show-icon
            :closable="false"
            class="auth-error"
          />

          <el-form
            v-if="isLogin"
            ref="loginFormRef"
            :model="loginForm"
            :rules="loginRules"
            label-position="top"
            size="large"
            require-asterisk-position="right"
            class="auth-form"
            @submit.prevent="handleSubmit"
          >
            <el-form-item label="学号 / 用户名" prop="username">
              <el-input
                v-model="loginForm.username"
                placeholder="请输入学号或用户名"
                autocomplete="username"
                maxlength="32"
              />
            </el-form-item>

            <el-form-item label="密码" prop="password">
              <el-input
                v-model="loginForm.password"
                type="password"
                show-password
                placeholder="请输入密码"
                autocomplete="current-password"
                maxlength="64"
              />
            </el-form-item>

            <el-button
              type="primary"
              round
              native-type="submit"
              :loading="submitting"
              :disabled="submitting"
              class="auth-submit"
            >
              登录
            </el-button>
          </el-form>

          <el-form
            v-else
            ref="registerFormRef"
            :model="registerForm"
            :rules="registerRules"
            label-position="top"
            size="large"
            require-asterisk-position="right"
            class="auth-form"
            @submit.prevent="handleSubmit"
          >
            <el-form-item label="学号 / 用户名" prop="username">
              <el-input
                v-model="registerForm.username"
                placeholder="3-32 位学号或用户名"
                autocomplete="username"
                maxlength="32"
              />
            </el-form-item>

            <el-form-item label="昵称" prop="nickname">
              <el-input
                v-model="registerForm.nickname"
                placeholder="显示给同校师生的昵称"
                maxlength="20"
              />
            </el-form-item>

            <el-form-item label="手机号" prop="phone">
              <el-input
                v-model="registerForm.phone"
                placeholder="用于线下交易或失物核实联系"
                autocomplete="tel"
                maxlength="11"
              />
            </el-form-item>

            <el-form-item label="密码" prop="password">
              <el-input
                v-model="registerForm.password"
                type="password"
                show-password
                placeholder="至少 8 位字符"
                autocomplete="new-password"
                maxlength="64"
              />
            </el-form-item>

            <el-form-item label="确认密码" prop="confirmPassword">
              <el-input
                v-model="registerForm.confirmPassword"
                type="password"
                show-password
                placeholder="请再次输入密码"
                autocomplete="new-password"
                maxlength="64"
              />
            </el-form-item>

            <el-button
              type="primary"
              round
              native-type="submit"
              :loading="submitting"
              :disabled="submitting"
              class="auth-submit"
            >
              注册
            </el-button>
          </el-form>

          <p class="auth-terms">登录即表示你同意遵守平台交易规范与校园管理规定。</p>
        </div>

        <div class="auth-pass-stub" aria-hidden="true">
          <EditorialIllustration scene="barcode" :size="136" />
          <span class="auth-pass-serial ct-num">2026 · 校园交易平台</span>
        </div>
      </section>
    </main>

    <footer class="auth-footer">
      <router-link to="/" class="auth-back">
        <ArrowLeft :size="14" :stroke-width="1.5" />
        <span>返回首页</span>
      </router-link>
    </footer>
  </div>
</template>

<style scoped>
.auth-page {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  background-color: var(--ct-bg-canvas);
}

.auth-topbar {
  padding: 20px 32px;
}

.auth-brand {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  color: var(--ct-text-primary);
}

.auth-brand__mark {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 4px 8px;
  font-family: var(--ct-font-mono);
  font-size: 11.5px;
  font-weight: 600;
  letter-spacing: 0.08em;
  line-height: 1.2;
  color: var(--ct-bg-surface);
  background-color: var(--ct-accent);
  border-radius: var(--ct-radius-xs);
  transition: var(--ct-transition);
}

.auth-brand:hover .auth-brand__mark {
  background-color: var(--ct-accent-hover);
}

.auth-brand__divider {
  width: 1px;
  height: 16px;
  background-color: var(--ct-border-strong);
}

.auth-brand__name {
  font-family: var(--ct-font-serif);
  font-size: 15px;
  font-weight: 600;
  line-height: 1.15;
  color: var(--ct-text-primary);
}

.auth-main {
  padding: 16px 24px;
  display: flex;
  justify-content: center;
}

.auth-card {
  position: relative;
  width: min(420px, 100%);
  background-color: var(--ct-bg-surface);
  border: 1px solid var(--ct-border);
  border-radius: var(--ct-radius-lg);
}

.auth-pass-head {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 13px 28px;
  background-color: var(--ct-bg-subtle);
  border-bottom: 1px dashed var(--ct-border-dashed);
  border-top-left-radius: calc(var(--ct-radius-lg) - 1px);
  border-top-right-radius: calc(var(--ct-radius-lg) - 1px);
}

.auth-pass-head__meta {
  position: relative;
  z-index: 1;
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.auth-pass-label {
  font-size: var(--ct-font-size-xs);
  font-weight: 600;
  color: var(--ct-text-primary);
}

.auth-pass-mode {
  font-size: var(--ct-font-size-xs);
  color: var(--ct-text-tertiary);
}

.auth-pass-stamp {
  position: absolute;
  top: -12px;
  right: 12px;
  opacity: 0.16;
  pointer-events: none;
  transform: rotate(12deg);
}

.auth-pass-notch {
  position: absolute;
  bottom: -9px;
  width: 16px;
  height: 16px;
  border-radius: 50%;
  background-color: var(--ct-bg-canvas);
  border: 1px solid var(--ct-border);
  z-index: 2;
}

.auth-pass-notch--left {
  left: -9px;
  clip-path: inset(0 0 0 8px);
}

.auth-pass-notch--right {
  right: -9px;
  clip-path: inset(0 8px 0 0);
}

.auth-pass-stub {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 13px 28px;
  background-color: var(--ct-bg-subtle);
  border-top: 1px dashed var(--ct-border-dashed);
  border-bottom-left-radius: calc(var(--ct-radius-lg) - 1px);
  border-bottom-right-radius: calc(var(--ct-radius-lg) - 1px);
}

.auth-pass-serial {
  font-size: var(--ct-font-size-xs);
  color: var(--ct-text-tertiary);
}

.auth-card__body {
  padding: 26px 32px 30px;
}

.auth-tabs {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  padding: 3px;
  background-color: var(--ct-bg-subtle);
  border: 1px solid var(--ct-border);
  border-radius: var(--ct-radius-md);
}

.auth-tab {
  height: 32px;
  border: 1px solid transparent;
  border-radius: var(--ct-radius-sm);
  background: transparent;
  font-family: inherit;
  font-size: var(--ct-font-size-sm);
  font-weight: 500;
  color: var(--ct-text-secondary);
  cursor: pointer;
  transition: var(--ct-transition);
}

.auth-tab:hover:not(.is-active) {
  color: var(--ct-text-primary);
}

.auth-tab.is-active {
  background-color: var(--ct-bg-surface);
  border-color: var(--ct-border);
  color: var(--ct-text-primary);
}

.auth-title {
  margin-top: 22px;
  font-family: var(--ct-font-serif);
  font-size: 24px;
  font-weight: 600;
  line-height: 1.3;
  letter-spacing: -0.015em;
}

.auth-subtitle {
  margin-top: 6px;
  font-size: var(--ct-font-size-base);
  color: var(--ct-text-secondary);
}

.auth-redirect-hint {
  margin-top: 12px;
  padding: 8px 12px;
  border: 1px solid #DFD3C5;
  border-radius: var(--ct-radius-sm);
  background-color: var(--ct-accent-soft);
  font-size: var(--ct-font-size-xs);
  color: var(--ct-accent);
}

.auth-error {
  margin-top: 14px;
}

.auth-form {
  margin-top: 22px;
}

.auth-submit {
  width: 100%;
  margin-top: 6px;
}

.auth-terms {
  margin-top: 18px;
  padding-top: 14px;
  border-top: 1px dashed var(--ct-border-dashed);
  text-align: center;
  font-size: var(--ct-font-size-xs);
  color: var(--ct-text-tertiary);
}

.auth-footer {
  padding: 20px 32px 28px;
  display: flex;
  justify-content: center;
}

.auth-back {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: var(--ct-font-size-sm);
  color: var(--ct-text-tertiary);
  transition: var(--ct-transition);
}

.auth-back:hover {
  color: var(--ct-accent);
}

@media (max-width: 480px) {
  .auth-topbar {
    padding: 16px 20px;
  }

  .auth-pass-head,
  .auth-pass-stub {
    padding: 12px 20px;
  }

  .auth-card__body {
    padding: 22px 20px 24px;
  }
}
</style>
