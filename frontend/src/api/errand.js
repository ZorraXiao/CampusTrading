// 跑腿服务模块 · 真实后端接口封装。

import request from '@/utils/request'
import {
  buildErrandCreatePayload,
  buildErrandListParams,
  normalizeErrand,
  normalizeErrandPage,
} from './errand-adapter'

/** 查询任务列表，params: { keyword, status, page, page_size }。 */
export function fetchErrandList(params) {
  return request
    .get('/errands', { params: buildErrandListParams(params) })
    .then((res) => normalizeErrandPage(res.data))
}

/** 查询单条任务详情。 */
export function fetchErrandDetail(id) {
  return request.get(`/errands/${encodeURIComponent(id)}`).then((res) => normalizeErrand(res.data))
}

/** 发布任务，payload: { start_location, end_location, fee_cents, item_desc, contact_info }。 */
export function createErrand(payload) {
  return request
    .post('/errands', buildErrandCreatePayload(payload))
    .then((res) => normalizeErrand(res.data))
}

/** 接单：pending -> in_progress。 */
export function acceptErrand(id) {
  return request
    .post(`/errands/${encodeURIComponent(id)}/accept`)
    .then((res) => normalizeErrand(res.data))
}

/** 确认送达：in_progress -> pending_confirm。 */
export function deliverErrand(id) {
  return request
    .post(`/errands/${encodeURIComponent(id)}/deliver`)
    .then((res) => normalizeErrand(res.data))
}

/** 确认完成：pending_confirm -> completed。 */
export function completeErrand(id) {
  return request
    .post(`/errands/${encodeURIComponent(id)}/complete`)
    .then((res) => normalizeErrand(res.data))
}
