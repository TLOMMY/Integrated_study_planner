/**
 * 全部后端接口。每个函数直接返回信封里的 data；失败时抛出 ApiError（见 request.js）。
 * 路径与后端 FastAPI 路由一一对应，可在 http://127.0.0.1:8000/docs 查看完整契约。
 */
import http from './request'

const noRedirect = { skipAuthRedirect: true }

export const authApi = {
  login: (identifier, password, remember = false) => http.post('/auth/login', { identifier, password, remember }, noRedirect),
  register: (payload) => http.post('/auth/register', payload, noRedirect),
  demo: () => http.post('/auth/demo', null, noRedirect),
  refresh: (remember = false) => http.post('/auth/refresh', { remember }, noRedirect),
  // 邮箱验证码：purpose = register 注册 / reset 找回密码 / bind 验证或换绑邮箱（需登录）
  options: () => http.get('/auth/options', noRedirect),
  sendEmailCode: (email, purpose) => http.post('/auth/email-code', { email, purpose }, noRedirect),
  resetPassword: (payload) => http.post('/auth/reset-password', payload, noRedirect),
}

export const userApi = {
  me: () => http.get('/users/me'),
  update: (payload) => http.put('/users/me', payload),
  changePassword: (payload) => http.put('/users/me/password', payload),
  changeEmail: (payload) => http.put('/users/me/email', payload),
  changePhone: (payload) => http.put('/users/me/phone', payload),
  logoutAll: () => http.post('/users/me/logout-all'),
  studyPrefs: () => http.get('/users/me/study-prefs'),
  saveStudyPrefs: (payload) => http.put('/users/me/study-prefs', payload),
  exportData: () => http.get('/users/me/export', { timeout: 30000 }),
  deleteAccount: (password) => http.delete('/users/me', { data: { password } }),
  verifyEmail: (code) => http.post('/users/me/verify-email', { code }),
  // 自定义头像：上传图片（服务器裁成 256px 正方形，存 COS 或本地）/ 删除改回 emoji
  uploadAvatar: (file) => {
    const form = new FormData()
    form.append('file', file)
    return http.post('/users/me/avatar', form, { timeout: 60000 })
  },
  deleteAvatar: () => http.delete('/users/me/avatar'),
}

export const feedbackApi = {
  submit: (payload) => http.post('/feedback', payload),
  // 截图先上传，提交反馈时引用返回的 name
  uploadImage: (file) => {
    const form = new FormData()
    form.append('file', file)
    return http.post('/feedback/images', form, { timeout: 30000 })
  },
  // 截图需要登录才能看：以 Blob 取回，再用 URL.createObjectURL 显示
  image: (name) => http.get(`/feedback/images/${name}`, { responseType: 'blob', timeout: 30000 }),
  mine: (all = false) => http.get('/feedback/mine', { params: all ? { all: true } : {} }),
  markRead: (id) => http.post(`/feedback/${id}/read`),
}

export const homeApi = {
  summary: (date) => http.get('/home/summary', { params: { date } }),
}

export const taskApi = {
  list: (params) => http.get('/task/list', { params }),
  detail: (id) => http.get(`/task/detail/${id}`),
  create: (payload) => http.post('/task/create', payload),
  update: (id, payload) => http.put(`/task/update/${id}`, payload),
  complete: (id) => http.put(`/task/complete/${id}`),
  uncomplete: (id) => http.put(`/task/uncomplete/${id}`),
  remove: (id) => http.delete(`/task/delete/${id}`),
  search: (q) => http.get('/task/list', { params: { view: 'all', q } }),
  batch: (payload) => http.post('/task/batch', payload),
  // 1.4：推迟与改期。move-to-day 在当天空闲段里依次排开，排不下的返回 overflow
  moveToDay: (ids, date) => http.post('/task/move-to-day', { ids, date }),
  postpone: (id, target, date) => http.post(`/task/postpone/${id}`, { target, date }),
  postpones: (id) => http.get(`/task/postpones/${id}`),
  // items: [{id, due_date, start_time}]；kind: spread 自动分散 / undo 撤销 / inbox 移到收集箱
  schedule: (items, kind = 'spread') => http.post('/task/schedule', { items, kind }),
  spreadPreview: () => http.get('/task/spread/preview'),
  lighten: () => http.get('/task/lighten'),
}

export const timetableApi = {
  get: (week) => http.get('/timetable', { params: { week } }),
  create: (payload) => http.post('/timetable', payload),
  update: (id, payload) => http.put(`/timetable/${id}`, payload),
  remove: (id) => http.delete(`/timetable/${id}`),
  saveSettings: (payload) => http.put('/timetable/settings', payload),
  // 多套课表：返回值都是切换 / 修改后的完整课表（含 sets）
  sets: () => http.get('/timetable/sets'),
  createSet: (payload) => http.post('/timetable/sets', payload),
  renameSet: (id, name) => http.put(`/timetable/sets/${id}`, { name }),
  activateSet: (id) => http.post(`/timetable/sets/${id}/activate`),
  removeSet: (id) => http.delete(`/timetable/sets/${id}`),
  // target：{ target: 'current' | 'new', setName }，导入到当前课表或新建一套
  importFile: (file, mode = 'preview', selected = null, target = null) => {
    const form = new FormData()
    form.append('file', file)
    if (selected) form.append('selected', selected.join(','))
    if (target?.target) form.append('target', target.target)
    if (target?.setName) form.append('set_name', target.setName)
    return http.post('/import/timetable', form, { params: { mode, replace: true }, timeout: 30000 })
  },
  // 教务网页：上传保存的 .html / .mhtml 页面（以文件上传，避开表单字段 1MB 限制）
  importWeb: (file, mode = 'preview', selected = null, target = null) => {
    const form = new FormData()
    form.append('file', file)
    if (selected) form.append('selected', selected.join(','))
    if (target?.target) form.append('target', target.target)
    if (target?.setName) form.append('set_name', target.setName)
    return http.post('/import/timetable/web', form, { params: { mode, replace: true }, timeout: 30000 })
  },
  // 图片 / PDF 交给大模型识别，只返回预览；后端模型超时 110 秒，这里放宽到 150 秒（含上传与 PDF 处理）
  recognize: (file, providerId = null, onUploadProgress = null) => {
    const form = new FormData()
    form.append('file', file)
    if (providerId) form.append('provider_id', providerId)
    return http.post('/import/timetable/ai', form, { timeout: 150000, onUploadProgress })
  },
  // 提交预览里勾选的课程（AI 识别结果），服务器重新校验后写入，不会再次调用模型
  commitCourses: (payload) => http.post('/import/timetable/commit', payload),
}

export const dayApi = {
  timeline: (date) => http.get('/day/timeline', { params: { date } }),
  // 一键排今天：本地规则排程（不消耗 AI 次数），先预览，确认后写入
  autoPlan: (date) => http.get('/day/auto-plan', { params: { date } }),
  commitAutoPlan: (items) => http.post('/day/auto-plan/commit', { items }),
  // 计划健康度：level = ok / notice / adjust
  health: () => http.get('/day/health'),
  healthPrompt: () => http.get('/day/health/ai-prompt'),
}

export const studyApi = {
  record: (payload) => http.post('/study/record', payload),
  stats: () => http.get('/study/stats'),
  leaderboard: () => http.get('/study/leaderboard'),
  // 1.4：成就展示位、复苏模式（回归三步）
  showcase: (codes) => http.put('/study/showcase', { codes }),
  // 等级贴纸：个人主页展示最多 3 张
  stickerShowcase: (keys) => http.put('/study/sticker-showcase', { keys }),
  recovery: () => http.get('/study/recovery'),
  startRecovery: () => http.post('/study/recovery/start'),
  weekViewed: () => http.post('/study/recovery/week-viewed'),
  // 每日任务、宝箱、退出周榜
  quests: () => http.get('/study/quests'),
  swapQuest: () => http.post('/study/quests/swap'),
  openChest: () => http.post('/study/quests/chest'),
  boardOptOut: (optOut) => http.put('/study/board-opt-out', { opt_out: optOut }),
}

export const planApi = {
  list: (status = 'all') => http.get('/study-plans', { params: { status } }),
  detail: (id) => http.get(`/study-plans/${id}`),
  create: (payload) => http.post('/study-plans', payload),
  update: (id, payload) => http.put(`/study-plans/${id}`, payload),
  remove: (id) => http.delete(`/study-plans/${id}`),
  restore: (ids) => http.post('/study-plans/trash/restore', { ids }),
  purge: (ids) => http.post('/study-plans/trash/purge', { ids }),
  emptyTrash: () => http.delete('/study-plans/trash'),
}

export const aiApi = {
  health: () => http.get('/ai/health'),
  // 大模型生成较慢，单独放宽超时（后端默认 45 秒）
  draft: (payload) => http.post('/ai/plan', payload, { timeout: 60000 }),
  commit: (draft) => http.post('/ai/plan/commit', draft),
  settings: () => http.get('/ai/settings'),
  activate: (active) => http.put('/ai/settings', { active }),
  // 当前使用的模型的思考强度：off / high / max
  setThinking: (thinking) => http.put('/ai/settings', { thinking }),
  // 服务器 DeepSeek 下选用的模型：deepseek-flash / deepseek-v4-pro
  setEnvModel: (envModel) => http.put('/ai/settings', { env_model: envModel }),
  createProvider: (payload) => http.post('/ai/providers', payload),
  updateProvider: (id, payload) => http.put(`/ai/providers/${id}`, payload),
  removeProvider: (id) => http.delete(`/ai/providers/${id}`),
  testProvider: (payload) => http.post('/ai/providers/test', payload, { timeout: 30000 }),
  listModels: (payload) => http.post('/ai/providers/models', payload, { timeout: 30000 }),
}
