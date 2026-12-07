import { test } from 'node:test'
import assert from 'node:assert/strict'
import dayjs from 'dayjs'
import { parseQuickAdd } from './quickAdd.js'

// 2026-10-22 是周四
const ref = dayjs('2026-10-22')

test('解析日期、时间、优先级与重复', () => {
  const r = parseQuickAdd('明天下午3点 复习高数 !高 每天', ref)
  assert.equal(r.title, '复习高数')
  assert.equal(r.due_date, '2026-10-23')
  assert.equal(r.start_time, '15:00')
  assert.equal(r.priority, 3)
  assert.equal(r.repeat_rule, 'daily')
})

test('周几与下周几', () => {
  assert.equal(parseQuickAdd('周五 交实验报告', ref).due_date, '2026-10-23')
  assert.equal(parseQuickAdd('周二 交实验报告', ref).due_date, '2026-10-27')
  assert.equal(parseQuickAdd('下周一 开组会', ref).due_date, '2026-10-26')
})

test('只有时间时默认今天，并识别半点与 HH:MM', () => {
  const r = parseQuickAdd('晚上八点半 背单词', ref)
  assert.equal(r.due_date, '2026-10-22')
  assert.equal(r.start_time, '20:30')
  assert.equal(parseQuickAdd('19:05 跑步', ref).start_time, '19:05')
})

test('时长与具体日期', () => {
  const r = parseQuickAdd('11月3日 写论文 90分钟', ref)
  assert.equal(r.due_date, '2026-11-03')
  assert.equal(r.duration_minutes, 90)
  assert.equal(r.title, '写论文')
})

test('只写重复规则时默认从今天开始', () => {
  const r = parseQuickAdd('每天 背单词', ref)
  assert.equal(r.repeat_rule, 'daily')
  assert.equal(r.due_date, '2026-10-22')
  assert.equal(r.title, '背单词')
})

test('点分日期 12.9；时间段自动算时长', () => {
  const r = parseQuickAdd('12.9 14:00-15:00 小组讨论', ref)
  assert.equal(r.due_date, '2026-12-09')
  assert.equal(r.start_time, '14:00')
  assert.equal(r.duration_minutes, 60)
  assert.equal(r.title, '小组讨论')
  assert.equal(parseQuickAdd('2026.12.9 讨论', ref).due_date, '2026-12-09')
  assert.equal(parseQuickAdd('14:00 - 15:30 讨论', ref).duration_minutes, 90)
})

test('英文与带小数的时长', () => {
  assert.equal(parseQuickAdd('背单词 60min', ref).duration_minutes, 60)
  assert.equal(parseQuickAdd('背单词 1h', ref).duration_minutes, 60)
  assert.equal(parseQuickAdd('背单词 1h', ref).title, '背单词')
  assert.equal(parseQuickAdd('背单词 1.5h', ref).duration_minutes, 90)
  assert.equal(parseQuickAdd('背单词 1h30m', ref).duration_minutes, 90)
  assert.equal(parseQuickAdd('背单词 45 mins', ref).duration_minutes, 45)
  assert.equal(parseQuickAdd('背单词 1.5小时', ref).duration_minutes, 90)
  assert.equal(parseQuickAdd('背单词 1小时30分钟', ref).duration_minutes, 90)
  assert.equal(parseQuickAdd('背单词 120分钟', ref).duration_minutes, 120)
})

test('写了时长以时长为准；结束早于开始只认开始；不像日期的不当日期', () => {
  assert.equal(parseQuickAdd('14:00-15:00 讨论 45分钟', ref).duration_minutes, 45)
  const bad = parseQuickAdd('15:00-14:00 讨论', ref)
  assert.deepEqual([bad.start_time, bad.duration_minutes, bad.title], ['15:00', 30, '讨论'])
  assert.equal(parseQuickAdd('学 Python3.10', ref).due_date, null)
  const odd = parseQuickAdd('13.40 讨论', ref)
  assert.deepEqual([odd.due_date, odd.title], [null, '13.40 讨论'])
})

test('没有可识别信息时原样作为标题', () => {
  const r = parseQuickAdd('读完《原则》', ref)
  assert.equal(r.title, '读完《原则》')
  assert.equal(r.due_date, null)
  assert.deepEqual(r.tokens, [])
})
