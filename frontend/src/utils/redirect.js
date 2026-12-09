/**
 * 校验站内回跳地址，拦截外部 URL、协议相对路径、登录页循环与普通用户越权跳后台。
 */
export function resolveSafeRedirect(rawRedirect, isAdmin = false) {
  const fallback = isAdmin ? '/admin' : '/'
  const candidate = Array.isArray(rawRedirect) ? rawRedirect[0] : rawRedirect
  if (typeof candidate !== 'string') return fallback

  const target = candidate.trim()
  if (!/^\/(?![/\\])/.test(target)) return fallback
  if (/^\/login(?:$|[/?#])/.test(target)) return fallback
  if (!isAdmin && /^\/admin(?:$|[/?#])/.test(target)) return fallback

  return target
}
