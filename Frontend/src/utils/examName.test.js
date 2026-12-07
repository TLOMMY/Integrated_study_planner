import { test } from 'node:test'
import assert from 'node:assert/strict'
import { suggestExamName } from './examName.js'

test('考试名称：学期最后 4 周内叫期末，否则叫考试；没有科目时为空', () => {
  // 2026-09-07 开学，20 周 → 2027-01-25 结束，最后 4 周从 2026-12-28 起
  assert.equal(suggestExamName('离散数学', '2027-01-10', '2026-09-07', 20), '离散数学期末')
  assert.equal(suggestExamName('离散数学', '2026-11-10', '2026-09-07', 20), '离散数学考试')
  assert.equal(suggestExamName(' 高等数学 ', '2026-12-28', '2026-09-07', 20), '高等数学期末')
  assert.equal(suggestExamName('高等数学', '2027-01-10', null), '高等数学考试', '没设开学日期')
  assert.equal(suggestExamName('', '2027-01-10', '2026-09-07'), '')
})
