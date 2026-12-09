import request from '@/utils/request'

/**
 * 用户登录：POST /api/v1/auth/login
 * 失败时（如 401 密码错误、403 账号封禁）交由调用方表单提示，不触发全局登录过期跳转。
 */
export function login(payload, config = {}) {
  return request
    .post('/auth/login', payload, {
      skipAuth: true,
      skipAuthRedirect: true,
      ...config,
    })
    .then((res) => res.data)
}

/**
 * 用户注册：POST /api/v1/auth/register
 */
export function register(payload, config = {}) {
  return request
    .post('/auth/register', payload, {
      skipAuth: true,
      skipAuthRedirect: true,
      ...config,
    })
    .then((res) => res.data)
}
