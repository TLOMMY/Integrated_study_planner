/**
 * 快速添加的自然语言解析：
 *   "明天下午3点 复习高数 !高 每天" -> { title: '复习高数', due_date: 明天, start_time: '15:00', priority: 3, repeat_rule: 'daily' }
 *   日期：今天 / 明天 / 后天 / 周三 / 下周一 / 11月3日 / 11/3 / 12.9 / 2026-12-09 / 3天后
 *   时间：19:30 / 晚上8点半；时间段 14:00-15:00 会自动算出时长（60 分钟）
 *   时长：45分钟 / 1小时 / 1.5小时 / 1小时30分钟 / 半小时 / 60min / 1h / 1.5h / 1h30m
 *         同时写了时间段和时长时以写的时长为准。
 * 纯函数，便于单元测试。
 */
import dayjs from 'dayjs'

const CN = { 零: 0, 一: 1, 二: 2, 两: 2, 三: 3, 四: 4, 五: 5, 六: 6, 七: 7, 八: 8, 九: 9, 十: 10 }
const WEEK = { 一: 1, 二: 2, 三: 3, 四: 4, 五: 5, 六: 6, 日: 7, 天: 7 }
const MAX_MINUTES = 480

const toNumber = (token) => {
  if (/^\d+(\.\d+)?$/.test(token)) return Number(token)
  if (token.startsWith('十')) return 10 + (CN[token[1]] || 0)
  if (token.length === 2 && token[1] === '十') return CN[token[0]] * 10
  if (token.length === 3 && token[1] === '十') return CN[token[0]] * 10 + CN[token[2]]
  return CN[token] ?? NaN
}

const NUM = '(\\d{1,2}|[零一二两三四五六七八九十]{1,3})'
// 时长的数量：可以带小数（1.5小时），也可以是三位数（120分钟）
const AMOUNT = '(\\d{1,3}(?:\\.\\d+)?|[零一二两三四五六七八九十]{1,3})'
const HM = '([01]?\\d|2[0-3])[:：]([0-5]\\d)'
// 英文时长：前后不能紧挨着字母或数字（"v1.5h""mp3m"这类不拆）；第一个分组是前面那个字符，替换时保留
const EN_HOURS = /([^A-Za-z0-9.])(\d{1,2}(?:\.\d+)?)\s*(?:hours?|hrs?|h)(?:(\d{1,2})(?:minutes?|mins?|m)?)?(?![A-Za-z0-9])/i
const EN_MINUTES = /([^A-Za-z0-9.])(\d{1,3})\s*(?:minutes?|mins?|m)(?![A-Za-z0-9])/i

const pad = (n) => String(n).padStart(2, '0')

export function parseQuickAdd(input, ref = dayjs()) {
  let text = ` ${String(input || '').trim()} `
  const base = dayjs(ref).startOf('day')
  const result = { due_date: null, start_time: null, priority: 0, repeat_rule: 'none', duration_minutes: 30 }
  // handler 返回 false = 这一段其实不算（比如 13.40 不是日期），留在名称里
  const take = (regex, handler) => {
    const match = text.match(regex)
    if (!match || handler(match) === false) return false
    text = text.replace(match[0], ' ')
    return true
  }
  // 同 take，但保留第一个分组（英文时长前面的那个字符）
  const takeKeep = (regex, handler) => {
    const match = text.match(regex)
    if (!match || handler(match) === false) return false
    text = text.replace(match[0], `${match[1]} `)
    return true
  }

  // 优先级：!高 / !!! / ！中
  take(/[!！](高|中|低|!{1,2})/, (m) => {
    result.priority = { 高: 3, 中: 2, 低: 1, '!': 2, '!!': 3 }[m[1]]
  })
  // 重复
  take(/每个?工作日/, () => (result.repeat_rule = 'weekdays'))
  take(/每天|每日/, () => (result.repeat_rule = 'daily'))
  take(/每周|每星期/, () => (result.repeat_rule = 'weekly'))

  // 时长（放在日期之前："1.5 小时"不能被当成 1月5日）
  let duration = 0
  const setDuration = (minutes) => {
    if (!Number.isFinite(minutes) || minutes <= 0) return false
    duration = Math.min(MAX_MINUTES, Math.round(minutes))
  }
  const durationRules = [
    () => take(new RegExp(`${AMOUNT}\\s*个?半小时`), (m) => setDuration(toNumber(m[1]) * 60 + 30)),
    () => take(/半个?小时/, () => setDuration(30)),
    () => take(new RegExp(`${AMOUNT}\\s*个?小时(?:${NUM}\\s*分钟?)?`), (m) => setDuration(toNumber(m[1]) * 60 + (m[2] ? toNumber(m[2]) : 0))),
    () => take(new RegExp(`${AMOUNT}\\s*分钟`), (m) => setDuration(toNumber(m[1]))),
    () => takeKeep(EN_HOURS, (m) => setDuration(Number(m[2]) * 60 + Number(m[3] || 0))),
    () => takeKeep(EN_MINUTES, (m) => setDuration(Number(m[2]))),
  ]
  durationRules.some((rule) => rule())

  // 日期
  const dateOf = (y, mo, d) => {
    const date = dayjs(new Date(y, mo - 1, d))
    return date.isValid() && date.month() === mo - 1 && date.date() === d ? date : null
  }
  // 只写月日：已经过去的日子算明年的
  const monthDay = (mo, d) => {
    const date = mo >= 1 && mo <= 12 ? dateOf(base.year(), mo, d) : null
    if (!date) return false
    result.due_date = date.isBefore(base) ? date.add(1, 'year') : date
  }
  take(/今天|今日/, () => (result.due_date = base))
  take(/明天|明日/, () => (result.due_date = base.add(1, 'day')))
  take(/后天/, () => (result.due_date = base.add(2, 'day')))
  take(/(下)?(?:周|星期|礼拜)([一二三四五六日天])/, (m) => {
    const target = WEEK[m[2]]
    const current = base.day() || 7
    let diff = target - current
    if (m[1]) diff += 7
    else if (diff < 0) diff += 7
    result.due_date = base.add(diff, 'day')
  })
  take(/(20\d{2})[-/.年](\d{1,2})[-/.月](\d{1,2})[日号]?/, (m) => {
    const date = dateOf(Number(m[1]), Number(m[2]), Number(m[3]))
    if (!date) return false
    result.due_date = date
  })
  take(/(\d{1,2})[月/](\d{1,2})[日号]?/, (m) => monthDay(Number(m[1]), Number(m[2])))
  // 12.9：必须单独成一段（前后是空格），"Python3.10"这类不算
  take(/\s(\d{1,2})\.(\d{1,2})(?=\s)/, (m) => monthDay(Number(m[1]), Number(m[2])))
  take(new RegExp(`${NUM}天后`), (m) => (result.due_date = base.add(toNumber(m[1]), 'day')))

  // 时间：14:00-15:00（时间段，自动算时长）/ 19:30 / 晚上8点 / 下午3点半
  let rangeMinutes = 0
  let rangeText = ''
  const minutesOf = (h, m) => Number(h) * 60 + Number(m)
  const timed =
    take(new RegExp(`${HM}\\s*[-~～—–至到]\\s*${HM}`), (m) => {
      result.start_time = `${pad(m[1])}:${m[2]}`
      const minutes = minutesOf(m[3], m[4]) - minutesOf(m[1], m[2])
      // 结束早于开始（跨午夜或写反了）：只认开始时间
      if (minutes > 0) {
        rangeMinutes = minutes
        rangeText = `${result.start_time}-${pad(m[3])}:${m[4]}`
      }
    }) || take(new RegExp(HM), (m) => (result.start_time = `${pad(m[1])}:${m[2]}`))
  if (!timed) {
    take(new RegExp(`(早上|上午|中午|下午|晚上|今晚)?\\s*${NUM}\\s*[点时](半|(\\d{1,2})分?)?`), (m) => {
      let hour = toNumber(m[2])
      if (Number.isNaN(hour) || hour > 23) return
      if (['下午', '晚上', '今晚'].includes(m[1]) && hour < 12) hour += 12
      if (m[1] === '中午' && hour < 6) hour += 12
      const minute = m[3] === '半' ? 30 : Number(m[4] || 0)
      result.start_time = `${pad(hour)}:${pad(Math.min(minute, 59))}`
      if (m[1] === '今晚' && !result.due_date) result.due_date = base
    })
  }
  if (duration) result.duration_minutes = duration
  else if (rangeMinutes) result.duration_minutes = Math.min(MAX_MINUTES, rangeMinutes)

  // 定了时刻或设置了重复却没给日期时，归到今天（后端按日期生成下一次重复）
  if ((result.start_time || result.repeat_rule !== 'none') && !result.due_date) result.due_date = base
  result.title = text.replace(/\s+/g, ' ').trim().replace(/^[,，、]+|[,，、]+$/g, '')
  result.due_date = result.due_date ? result.due_date.format('YYYY-MM-DD') : null

  result.tokens = []
  if (result.due_date) result.tokens.push({ icon: 'lucide:calendar', text: result.due_date === base.format('YYYY-MM-DD') ? '今天' : dayjs(result.due_date).format('M/D') })
  if (result.start_time) result.tokens.push({ icon: 'lucide:clock', text: (!duration && rangeText) || result.start_time })
  if (duration || rangeMinutes) result.tokens.push({ icon: 'lucide:hourglass', text: `${result.duration_minutes} 分钟` })
  if (result.priority) result.tokens.push({ icon: 'lucide:flag', text: ['', '低', '中', '高'][result.priority] })
  if (result.repeat_rule !== 'none') result.tokens.push({ icon: 'lucide:repeat', text: { daily: '每天', weekdays: '工作日', weekly: '每周' }[result.repeat_rule] })
  return result
}
