const CATEGORY_NAMES = {
  1: '书籍教材',
  2: '数码电子',
  3: '生活用品',
  4: '运动户外',
  5: '服饰鞋包',
  6: '其他闲置',
}

const MODERATION_ACTIONS = {
  'take-down': 'take_down',
  restore: 'restore',
  delete: 'soft_delete',
}

export function buildAdminBanRequest(id, banned, payload = {}) {
  return {
    method: 'patch',
    url: `/admin/users/${encodeURIComponent(id)}/status`,
    data: {
      is_active: !banned,
      reason: String(payload?.reason || '').trim(),
    },
  }
}

export function buildAdminModerationRequest(kind, id, action, payload = {}) {
  return {
    method: 'patch',
    url: `/admin/${kind}/${encodeURIComponent(id)}/status`,
    data: {
      action: MODERATION_ACTIONS[action] || action,
      reason: String(payload?.reason || '').trim(),
    },
  }
}

export function buildPersonalActionRequest(kind, id, action) {
  const method = action === 'off-shelf' ? 'put' : action === 'resolve' ? 'patch' : 'post'
  return {
    method,
    url: `/${kind}/${encodeURIComponent(id)}/${action}`,
  }
}

export function normalizeAdminItem(row) {
  if (!row || typeof row !== 'object') return row
  const publisherNickname =
    row.publisher_nickname || row.owner_nickname || row.seller_name || ''
  const categoryName =
    row.category_name || CATEGORY_NAMES[Number(row.category_id)] || ''
  return {
    ...row,
    publisher_nickname: publisherNickname,
    ...(categoryName ? { category_name: categoryName } : {}),
  }
}

export function normalizeAdminPage(data) {
  if (!data || !Array.isArray(data.items)) return data
  return {
    ...data,
    items: data.items.map(normalizeAdminItem),
  }
}
