import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { getProfile } from '@/api/user'
import { isDemoToken, profileAdminMock } from '@/features/profile-admin/config'

export const ACCESS_TOKEN_KEY = 'ct_access_token'
export const USER_INFO_KEY = 'ct_user_info'

function getStorage() {
  try {
    return typeof window !== 'undefined' ? window.localStorage : null
  } catch {
    return null
  }
}

function readToken() {
  const storage = getStorage()
  if (!storage) return ''
  try {
    const raw = storage.getItem(ACCESS_TOKEN_KEY)
    return typeof raw === 'string' ? raw.trim() : ''
  } catch {
    return ''
  }
}

function writeToken(token) {
  const storage = getStorage()
  if (!storage) return
  try {
    if (token) {
      storage.setItem(ACCESS_TOKEN_KEY, token)
    } else {
      storage.removeItem(ACCESS_TOKEN_KEY)
    }
  } catch {
    // 忽略无痕模式或存储配额异常
  }
}

function normalizeUserInfo(raw) {
  if (!raw || typeof raw !== 'object') return null
  return {
    ...raw,
    // 后端主键为 BIGINT，对外接口以字符串返回，这里强制保持字符串防止前端精度丢失
    id: raw.id !== undefined && raw.id !== null ? String(raw.id) : '',
    username: raw.username ?? '',
    nickname: raw.nickname ?? '',
    phone: raw.phone ?? '',
    avatar_url: raw.avatar_url ?? '',
    role: raw.role ?? 'user',
    is_active: raw.is_active === undefined ? true : Boolean(raw.is_active),
  }
}

function readUserInfo() {
  const storage = getStorage()
  if (!storage) return null
  try {
    const raw = storage.getItem(USER_INFO_KEY)
    if (!raw) return null
    return normalizeUserInfo(JSON.parse(raw))
  } catch {
    try {
      storage.removeItem(USER_INFO_KEY)
    } catch {
      // ignore
    }
    return null
  }
}

function writeUserInfo(user) {
  const storage = getStorage()
  if (!storage) return
  try {
    if (user) {
      storage.setItem(USER_INFO_KEY, JSON.stringify(user))
    } else {
      storage.removeItem(USER_INFO_KEY)
    }
  } catch {
    // ignore
  }
}

export const useAuthStore = defineStore('auth', () => {
  const token = ref(readToken())
  const userInfo = ref(readUserInfo())
  const sessionVerified = ref(!token.value)
  let hydratePromise = null

  const isLoggedIn = computed(() => Boolean(token.value))
  const isAdmin = computed(
    () =>
      Boolean(token.value) &&
      userInfo.value?.role === 'admin' &&
      userInfo.value?.is_active !== false
  )

  /**
   * 写入认证凭据与用户信息，支持 (token, userInfo) 或 ({ access_token, user }) 两种传参。
   */
  function setAuth(tokenOrPayload, maybeUser) {
    let nextToken = ''
    let hasUser = false
    let nextUser = null

    if (tokenOrPayload && typeof tokenOrPayload === 'object') {
      nextToken = tokenOrPayload.access_token ?? tokenOrPayload.token ?? ''
      if ('user' in tokenOrPayload || 'userInfo' in tokenOrPayload) {
        hasUser = true
        nextUser = tokenOrPayload.user ?? tokenOrPayload.userInfo ?? null
      }
    } else {
      nextToken = tokenOrPayload ?? ''
      if (maybeUser !== undefined) {
        hasUser = true
        nextUser = maybeUser
      }
    }

    const normalizedToken = typeof nextToken === 'string' ? nextToken.trim() : String(nextToken || '')
    token.value = normalizedToken
    writeToken(normalizedToken)

    if (hasUser) {
      const normalizedUser = normalizeUserInfo(nextUser)
      userInfo.value = normalizedUser
      writeUserInfo(normalizedUser)
    }

    sessionVerified.value = !normalizedToken || hasUser
  }

  /**
   * 增量更新当前用户资料并同步持久化到 localStorage。
   */
  function updateUserInfo(patch) {
    if (!patch || typeof patch !== 'object') return
    const merged = normalizeUserInfo({
      ...(userInfo.value || {}),
      ...patch,
    })
    userInfo.value = merged
    writeUserInfo(merged)
  }

  /**
   * 清空内存与本地存储中的登录态。
   */
  function clearAuth() {
    token.value = ''
    userInfo.value = null
    sessionVerified.value = true
    writeToken('')
    writeUserInfo(null)
  }

  /**
   * 启动或刷新后通过 /users/me 校验已有 token 并同步最新资料与角色。
   */
  async function hydrateSession() {
    if (!token.value) {
      sessionVerified.value = true
      return null
    }
    if (profileAdminMock && isDemoToken(token.value)) {
      sessionVerified.value = true
      return userInfo.value
    }
    if (sessionVerified.value) {
      return userInfo.value
    }
    if (hydratePromise) {
      return hydratePromise
    }

    const activeToken = token.value
    hydratePromise = getProfile({
      skipErrorToast: true,
      skipAuthRedirect: true,
      timeout: 5000,
    })
      .then((profile) => {
        if (token.value !== activeToken) return userInfo.value
        if (!profile || profile.is_active === false) {
          clearAuth()
          return null
        }
        updateUserInfo(profile)
        sessionVerified.value = true
        return userInfo.value
      })
      .catch((error) => {
        if (token.value !== activeToken) return userInfo.value
        const status = error?.response?.status
        if (status === 401 || status === 403) {
          clearAuth()
          return null
        }
        // 网络异常或后端暂不可达时保留本地状态并结束本次校验，避免阻塞页面切换
        sessionVerified.value = true
        return userInfo.value
      })
      .finally(() => {
        hydratePromise = null
      })

    return hydratePromise
  }

  return {
    token,
    userInfo,
    sessionVerified,
    isLoggedIn,
    isAdmin,
    setAuth,
    updateUserInfo,
    clearAuth,
    hydrateSession,
  }
})
