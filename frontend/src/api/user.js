import request from '@/utils/request'

/**
 * 获取当前登录用户资料：GET /api/v1/users/me
 */
export function getProfile(config = {}) {
  return request.get('/users/me', config).then((res) => res.data)
}

/**
 * 修改当前登录用户资料：PATCH /api/v1/users/me
 */
export function updateProfile(payload, config = {}) {
  return request.patch('/users/me', payload, config).then((res) => res.data)
}
