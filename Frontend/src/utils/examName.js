import dayjs from 'dayjs'

/**
 * 考试名称的默认写法：考试日期落在学期最后 4 周内叫"{科目}期末"，否则叫"{科目}考试"。
 * 没设开学日期时按"{科目}考试"。
 */
export function suggestExamName(subject, examDate, semesterStart, totalWeeks = 20) {
  const name = String(subject || '').trim()
  if (!name) return ''
  if (examDate && semesterStart) {
    const end = dayjs(semesterStart).add(Number(totalWeeks) || 20, 'week')
    const finalsStart = end.subtract(4, 'week')
    const day = dayjs(examDate)
    if (!day.isBefore(finalsStart, 'day') && day.isBefore(end.add(2, 'week'), 'day')) return `${name}期末`
  }
  return `${name}考试`
}
