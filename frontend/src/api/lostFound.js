import request from '@/utils/request'

/** 信息类型文案映射，供列表 / 详情 / 发布页共用。 */
export const ITEM_TYPE_LABEL = {
  lost: '寻物启事',
  found: '拾物招领',
}

/** 查询信息列表，params: { keyword, item_type, page, page_size }。 */
export function fetchLostFoundList(params) {
  return request.get('/lost-found', { params }).then((res) => res.data)
}

/** 查询单条信息详情。 */
export function fetchLostFoundDetail(id) {
  return request.get(`/lost-found/${id}`).then((res) => res.data)
}

/** 读取当前登录用户可编辑的记录。 */
export function fetchMyLostFoundDetail(id) {
  return request.get(`/users/me/lost-found/${id}`).then((res) => res.data)
}

/** 图片组件提供本地预览，用文件字段提交带图发布。 */
export async function createLostFoundItem(payload, imagePreview) {
  if (!imagePreview) {
    const response = await request.post('/lost-found', payload)
    return response.data
  }

  const image = await (await fetch(imagePreview)).blob()
  const form = new FormData()
  for (const [field, value] of Object.entries(payload)) {
    form.append(field, value)
  }
  form.append('image', image, 'lost-found-photo')
  const response = await request.post('/lost-found/with-image', form)
  return response.data
}

export function updateLostFoundItem(id, payload) {
  return request.patch(`/lost-found/${id}`, payload).then((res) => res.data)
}

/** 由发布者确认物品已找回或归还。 */
export function resolveLostFoundItem(id) {
  return request.patch(`/lost-found/${id}/resolve`).then((res) => res.data)
}
