/**
 * 功能说明文档用的截图：npm run shots
 * 在临时库里注册一个新账号，造出要演示的数据（两天的逾期任务时间重叠、推迟堆积、断签……），
 * 逐个功能截"手机 390×844"的图，存到 C++实训/测试反馈/1.4功能说明/img/。
 * 每张图失败只记一行，不影响其他截图。
 */
import { mkdirSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..')
const OUT = join(ROOT, 'C++实训', '测试反馈', '1.4功能说明', 'img')

const pad = (n) => String(n).padStart(2, '0')
const day = (offset) => {
  const d = new Date(Date.now() + offset * 86400000)
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}

export async function takeShots({ browser, base, api }) {
  mkdirSync(OUT, { recursive: true })
  const email = `shots${Date.now() % 1e6}@example.com`
  const password = 'secret123'
  const call = async (method, path, body, token) => {
    const res = await fetch(`${api}${path}`, {
      method,
      headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}) },
      body: body ? JSON.stringify(body) : undefined,
    })
    const data = await res.json()
    if (data.code !== 200) throw new Error(`${method} ${path}：${data.message}`)
    return data.data
  }

  // ---------------------------------------------------------------- 造数据
  const reg = await call('POST', '/auth/register', { email, password, full_name: '小林' })
  const token = reg.access_token
  const me = reg.user
  // 学期：12 周前开学、共 16 周，这样 3 周后的考试落在"最后 4 周"里
  await call('PUT', '/timetable/settings', { semester_start: day(-84), total_weeks: 16 }, token)
  const task = (body) => call('POST', '/task/create', body, token)
  const a = await task({ title: '离散数学作业', subject: '离散数学', due_date: day(0), start_time: '19:30', duration_minutes: 50 })
  const b = await task({ title: '英语听力', subject: '大学英语', due_date: day(0), start_time: '19:40', duration_minutes: 50 })
  const c = await task({ title: '小组讨论', subject: '软件工程', due_date: day(0), start_time: '15:00', duration_minutes: 60, location: '图书馆三楼 A302', deadline: day(3) })
  const piles = []
  for (const [i, title] of ['线代习题', '物理实验报告', '高数错题整理', '读书笔记', '数据结构上机', 'C++ 大作业', '英语单词'].entries()) {
    piles.push(await task({ title, due_date: day(1), duration_minutes: 60, priority: i < 2 ? 3 : 1 }))
  }
  // 后端脚本：把两个任务改成"前天、昨天"（制造两天的逾期叠在同一时刻），并造推迟记录、断签
  const { execSync } = await import('node:child_process')
  const py = `
import sys, datetime
sys.path.insert(0, '.')
from app.core.database import SessionLocal
from app.core import timeutil
from app.models import StudyTask, TaskPostpone, FocusRecord, User
from app.services.tasks import apply_schedule
db = SessionLocal()
t = timeutil.today()
d = lambda n: (t + datetime.timedelta(days=n)).isoformat()
for tid, off, hm in ((${a.id}, -2, '19:30'), (${b.id}, -1, '19:40')):
    task = db.get(StudyTask, tid); apply_schedule(task, d(off), hm, 50); task.first_due_date = d(off)
for tid in (${piles.map((p) => p.id).join(',')}):
    task = db.get(StudyTask, tid); task.postpone_count = 2 if tid != ${piles[0].id} else 3
    db.add(TaskPostpone(user_id=${me.id}, task_id=tid, from_date=d(-3), to_date=d(1), days=4, kind='postpone', event_date=t))
for task in db.query(StudyTask).filter(StudyTask.user_id == ${me.id}):
    task.created_at = task.created_at - datetime.timedelta(hours=2)
for off in (-5, -4, -3):
    db.add(FocusRecord(user_id=${me.id}, record_date=d(off), duration_minutes=40, subject='高等数学'))
u = db.get(User, ${me.id}); u.onboarded_at = timeutil.now()
db.commit()
`
  // 写成临时文件再执行（Windows 的 cmd 不能可靠地传多行 python -c）
  const { writeFileSync } = await import('node:fs')
  const { tmpdir } = await import('node:os')
  const script = join(tmpdir(), `shots-seed-${Date.now()}.py`)
  writeFileSync(script, py, 'utf8')
  if (!process.env.SHOTS_DB) throw new Error('缺少 SHOTS_DB（要通过 npm run shots 运行）')
  execSync(`python "${script}"`, { cwd: join(ROOT, 'Backend+AI-interface'), stdio: 'inherit', env: { ...process.env, DATABASE_URL: process.env.SHOTS_DB } })

  console.log('  健康度：', JSON.stringify((await call('GET', '/day/health', null, token)).reasons))
  const context = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, locale: 'zh-CN', deviceScaleFactor: 2 })
  // 不显示"番茄钟在这里"的一次性提示，免得挡住要截的内容
  await context.addInitScript(() => localStorage.setItem('hint-focus-entry', '1'))
  const page = await context.newPage()
  page.setDefaultTimeout(15000)
  const shot = async (name, fn) => {
    try {
      await fn()
      await page.waitForTimeout(500)
      await page.screenshot({ path: join(OUT, `${name}.png`) })
      console.log(`  ✓ ${name}`)
    } catch (error) {
      console.log(`  ✗ ${name}：${error.message.split('\n')[0]}`)
    }
  }
  const sheet = () => page.getByRole('dialog').last()
  const closeSheet = async () => {
    await page.keyboard.press('Escape')
    await page.waitForTimeout(400)
  }

  // ---------------------------------------------------------------- 登录：30 天免登录
  await shot('01-login-remember', async () => {
    await page.goto(`${base}/login`)
    await page.getByPlaceholder('邮箱或用户名').fill(email)
    await page.getByPlaceholder('密码').fill(password)
    await page.getByText('30 天内免登录').click()
  })
  await page.getByRole('button', { name: '登录', exact: true }).last().click()
  await page.waitForURL(/\/view/)

  // ---------------------------------------------------------------- 日程：健康度提示
  await shot('02-health-banner', async () => {
    await page.goto(`${base}/view`)
    // 第一次进来"需要调整"会自动弹出处理面板，先截面板，再关掉看提示条
    await sheet().getByText('让 AI 重新规划').waitFor()
  })
  await closeSheet()
  await shot('03-health-strip', async () => {
    await page.getByText('看看办法').waitFor()
  })
  await shot('04-spread-preview', async () => {
    await page.getByText('看看办法').click()
    await sheet().getByText('自动分散').first().click()
    await sheet().getByText('按这样排').waitFor()
  })
  await closeSheet()
  await closeSheet()

  // ---------------------------------------------------------------- 任务页：逾期移到今天（修复前叠在一起，修复后排开）
  await shot('05-overdue-before', async () => {
    await page.goto(`${base}/today-task`)
    await page.getByText('全部移到今天').waitFor()
  })
  await page.getByText('全部移到今天').click()
  // 今天可能排不下（晚上运行时）：确认框里选"排到明天"
  await page.getByRole('alertdialog').getByRole('button', { name: '排到明天' }).click({ timeout: 3000 }).catch(() => {})
  await page.waitForTimeout(800)
  await shot('06-overdue-after', async () => {
    await page.goto(`${base}/view`)
    await page.keyboard.press('Escape').catch(() => {})
    await page.getByText('离散数学作业').first().waitFor()
    // 滚到被排开的两个任务那里
    await page.getByText('离散数学作业').first().evaluate((el) => el.scrollIntoView({ block: 'center' }))
  })

  // ---------------------------------------------------------------- 一键推迟 + 地点
  await shot('07-postpone-sheet', async () => {
    await page.goto(`${base}/today-task`)
    await page.getByRole('button', { name: '推迟：小组讨论' }).first().click()
    await sheet().getByText('今天稍后').waitFor()
  })
  await sheet().getByRole('button', { name: /^明天/ }).click()
  await page.waitForTimeout(800)
  await shot('08-task-edit-location', async () => {
    // 推迟到了明天：在日程页切到明天，点时间轴上的任务打开编辑
    await page.goto(`${base}/view`)
    await page.getByRole('button', { name: '下一周' }).first().waitFor()
    const d = new Date(Date.now() + 86400000)
    await page.getByRole('button', { name: new RegExp(`^${d.getMonth() + 1}月${d.getDate()}日`) }).first().click()
    await page.getByText('小组讨论').first().click()
    await sheet().getByText('推迟过 1 次').scrollIntoViewIfNeeded()
  })
  await shot('08b-task-edit-fields', async () => {
    await sheet().getByText('地点（可选）').evaluate((el) => el.scrollIntoView({ block: 'center' }))
  })
  await closeSheet()

  // ---------------------------------------------------------------- 考试名称自动填写
  await shot('09-exam-autoname', async () => {
    await page.goto(`${base}/timetable?exams=1`)
    await sheet().getByRole('button', { name: '添加考试', exact: true }).last().click()
    await sheet().getByPlaceholder(/如 离散数学/).fill('离散数学')
    await sheet().locator('input[type="date"]').first().fill(day(21))
    await page.waitForTimeout(300)
  })
  await shot('10-exam-hint', async () => {
    await sheet().getByPlaceholder('如 高等数学期末').fill('离散期末考')
    await sheet().getByText(/用「离散数学/).waitFor()
  })
  await closeSheet()

  // ---------------------------------------------------------------- 成长页：回归三步、三张卡片、今日目标说明、成就
  await shot('11-growth-recovery', async () => {
    await page.goto(`${base}/statistics`)
    await page.getByText('回归三步').first().waitFor()
  })
  await shot('12-growth-cards', async () => {
    await page.getByText('累计小时').first().evaluate((el) => el.scrollIntoView({ block: 'center' }))
  })
  await shot('12b-goal-info', async () => {
    await page.getByRole('button', { name: '今日目标说明' }).click()
    await page.getByText('去修改目标').waitFor()
  })
  await page.mouse.click(10, 10)
  await shot('13-achievements', async () => {
    await page.getByRole('heading', { name: '成就' }).scrollIntoViewIfNeeded()
    await page.getByText('下一个目标').waitFor()
  })
  await shot('14-achievements-hidden', async () => {
    await page.getByText(/已发现 \d+\/\d+/).scrollIntoViewIfNeeded()
  })
  await shot('15-achievement-detail', async () => {
    await page.getByRole('button', { name: /学习天数/ }).first().click()
    await page.getByText(/学习天数系列 · 第 \d 阶/).waitFor()
  })
  await closeSheet()
  await shot('16-leaderboard', async () => {
    await page.getByRole('heading', { name: '本周 XP 排行' }).scrollIntoViewIfNeeded()
  })

  await context.close()
  console.log(`\n截图在 ${OUT}`)
}
