/**
 * 将后端嵌套的 publisher / accepter 对象展开为页面所需的扁平字段。
 */
export function normalizeErrand(item) {
  if (!item || typeof item !== 'object') return item
  const publisherId =
    item.publisher_id !== undefined && item.publisher_id !== null
      ? String(item.publisher_id)
      : item.publisher?.id !== undefined && item.publisher?.id !== null
        ? String(item.publisher.id)
        : ''
  const accepterId =
    item.accepter_id !== undefined && item.accepter_id !== null
      ? String(item.accepter_id)
      : item.accepter?.id !== undefined && item.accepter?.id !== null
        ? String(item.accepter.id)
        : null

  return {
    ...item,
    id: item.id !== undefined && item.id !== null ? String(item.id) : '',
    publisher_id: publisherId,
    publisher_nickname: item.publisher_nickname ?? item.publisher?.nickname ?? '',
    accepter_id: accepterId,
    accepter_nickname: item.accepter_nickname ?? item.accepter?.nickname ?? null,
  }
}

export function normalizeErrandPage(data) {
  const items = Array.isArray(data?.items) ? data.items.map(normalizeErrand) : []
  return {
    ...data,
    items,
    total: Number(data?.total) || 0,
    page: Number(data?.page) || 1,
    page_size: Number(data?.page_size) || items.length,
  }
}

export function buildErrandListParams(params = {}) {
  const query = {}
  const keyword = typeof params.keyword === 'string' ? params.keyword.trim() : ''
  if (keyword) query.keyword = keyword
  if (params.status) query.status = params.status
  if (params.page !== undefined && params.page !== '') query.page = params.page
  if (params.page_size !== undefined && params.page_size !== '') query.page_size = params.page_size
  if (params.sort) query.sort = params.sort
  if (params.order) query.order = params.order
  return query
}

export function buildErrandCreatePayload(payload = {}) {
  const body = {
    start_location: String(payload.start_location || '').trim(),
    end_location: String(payload.end_location || '').trim(),
    fee_cents: Number(payload.fee_cents),
    item_desc: String(payload.item_desc || '').trim(),
  }
  const contact = typeof payload.contact_info === 'string' ? payload.contact_info.trim() : ''
  if (contact) {
    body.contact_info = contact
  }
  return body
}
