/**
 * 核心流程。每个流程拿到 { page, context, base, viewport, state }，按顺序执行；
 * critical: true 的流程失败时跳过本尺寸后面的流程（例如没登录上，后面都没意义）。
 */
const assert = (ok, message) => {
  if (!ok) throw new Error(message)
}

/** 关掉可能弹出的庆祝层（升级 / 达成目标 / 新成就）。 */
async function dismissCelebration(page) {
  for (let i = 0; i < 3; i++) {
    const btn = page.getByRole('button', { name: '太棒了' })
    if (!(await btn.isVisible().catch(() => false))) return
    await btn.click()
    await page.waitForTimeout(300)
  }
}

/** 确认框（ConfirmHost）里点某个按钮。 */
const confirmDialog = (page, text) => page.getByRole('alertdialog').getByRole('button', { name: text, exact: true }).click()

export const FLOWS = [
  {
    name: '演示账号登录',
    critical: true,
    async run({ page, base }) {
      await page.goto(`${base}/login`)
      await page.getByText('一键体验演示账号').click()
      // 登录后落在日程页；后面的任务流程在任务页做
      await page.waitForURL(/\/view/)
      await page.goto(`${base}/today-task`)
      await page.getByPlaceholder('搜索任务：标题、科目、备注').waitFor()
    },
  },
  {
    name: '新建任务',
    async run({ page, state, viewport }) {
      state.title = `端到端测试任务 ${viewport.name} ${Date.now() % 100000}`
      await page.getByRole('button', { name: '添加任务' }).first().click()
      const sheet = page.getByRole('dialog')
      await sheet.getByLabel('一句话添加任务').fill(state.title)
      await sheet.getByRole('button', { name: '添加任务' }).click()
      await sheet.waitFor({ state: 'detached' })
      await page.getByText(state.title, { exact: true }).first().waitFor()
    },
  },
  {
    name: '推迟任务',
    async run({ page, state }) {
      // 新建的任务排在今天：卡片上的"推迟"→ 明天，以服务器为准确认日期变了、推迟次数 +1
      await page.getByRole('button', { name: `推迟：${state.title}` }).first().click()
      const sheet = page.getByRole('dialog', { name: '推迟到…' })
      await sheet.getByRole('button', { name: /^明天/ }).click()
      await sheet.waitFor({ state: 'detached' })
      await page.waitForFunction(async (title) => {
        const res = await fetch(`/api/task/list?view=all&q=${encodeURIComponent(title)}`, { headers: { Authorization: `Bearer ${localStorage.getItem('access_token')}` } })
        const task = (await res.json()).data.items.find((t) => t.title === title)
        const d = new Date(Date.now() + 86400000)
        const tomorrow = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
        return task && task.due_date === tomorrow && task.postpone_count === 1
      }, state.title, { polling: 300 })
    },
  },
  {
    name: '完成任务',
    async run({ page, state }) {
      // 新建的任务没有日期时在「即将」里，带今天日期时在「今天」里：先在当前列表找，找不到用搜索
      let row = page.locator('article, li, div').filter({ has: page.getByText(state.title, { exact: true }) }).filter({ has: page.getByRole('button', { name: '完成任务' }) }).last()
      if (!(await row.count())) {
        await page.getByPlaceholder('搜索任务：标题、科目、备注').fill(state.title)
        row = page.locator('div').filter({ has: page.getByText(state.title, { exact: true }) }).filter({ has: page.getByRole('button', { name: '完成任务' }) }).last()
      }
      await row.getByRole('button', { name: '完成任务' }).click()
      await dismissCelebration(page)
      // 以服务器为准确认已完成
      await page.waitForFunction(async (title) => {
        const res = await fetch(`/api/task/list?view=all&q=${encodeURIComponent(title)}`, { headers: { Authorization: `Bearer ${localStorage.getItem('access_token')}` } })
        const data = (await res.json()).data
        const items = Array.isArray(data) ? data : data?.items || Object.values(data || {}).flat()
        return items.some((t) => t?.title === title && t.completed)
      }, state.title, { polling: 300, timeout: 8000 })
    },
  },
  {
    name: '开始并结束一次专注',
    async run({ page, base }) {
      await page.goto(`${base}/focus-timer`)
      await page.getByRole('button', { name: /开始专注/ }).click()
      await page.getByRole('button', { name: '暂停' }).waitFor()
      // 专注满 1 分钟才会记录：计时基于 Date.now() 差值，把页面时钟往前拨 2 分钟
      await page.evaluate(() => {
        const realNow = Date.now.bind(Date)
        Date.now = () => realNow() + 2 * 60 * 1000 + 5000
      })
      await page.waitForTimeout(1200)
      await page.getByRole('button', { name: '提前完成' }).click()
      await confirmDialog(page, '结束并记录')
      await page.getByText(/专注了 \d+ 分钟|本次未计入/).waitFor()
      await dismissCelebration(page)
      await page.getByRole('button', { name: '完成', exact: true }).click()
      await page.waitForURL((url) => !url.pathname.startsWith('/focus-timer'))
      // 恢复真实时钟，避免影响后面的流程
      await page.reload()
    },
  },
  {
    name: '日程切换日 / 周 / 月',
    async run({ page, base }) {
      await page.goto(`${base}/view`)
      for (const [label, check] of [
        ['周', /\d+月\d+日 – \d+月\d+日/],
        ['月', /\d{4} 年 \d+ 月/],
        ['日', /周[一二三四五六日]|今天|\d+月\d+日/],
      ]) {
        await page.getByRole('button', { name: label, exact: true }).filter({ visible: true }).first().click()
        await page.getByRole('button', { name: label, exact: true, pressed: true }).filter({ visible: true }).first().waitFor()
        await page.getByText(check).first().waitFor()
      }
    },
  },
  {
    name: '成长页成就',
    async run({ page, base }) {
      await page.goto(`${base}/statistics`)
      await page.getByRole('heading', { name: '成就' }).waitFor()
      await page.getByText(/已发现 \d+\/\d+/).waitFor()
      // 系列成就一行一个，点开能看到第几阶
      await page.getByRole('button', { name: /学习天数/ }).first().click()
      await page.getByText(/学习天数系列 · 第 \d 阶/).waitFor()
      await page.keyboard.press('Escape')
    },
  },
  {
    name: '打开 AI 页',
    async run({ page, base }) {
      await page.goto(`${base}/ai`)
      await page.locator('textarea, input[type="text"]').filter({ visible: true }).last().waitFor()
    },
  },
  {
    name: '导入考试安排',
    async run({ page, base, viewport }) {
      const day = new Date(Date.now() + 40 * 86400000).toISOString().slice(0, 10)
      const title = `端到端考试${viewport.name}${Date.now() % 10000}`
      await page.goto(`${base}/timetable?exams=import`)
      const sheet = page.getByRole('dialog', { name: '导入考试安排' })
      await sheet.getByPlaceholder(/从教务系统或通知里复制过来/).fill(`${title}  ${day} 09:00-11:00  教一 201  座位号 15`)
      await sheet.getByRole('button', { name: '识别', exact: true }).click()
      await sheet.getByText('直接读取，未使用 AI').waitFor()
      await sheet.getByRole('button', { name: '导入 1 场' }).click()
      // 回到考试列表，能看到刚导入的，时间是一个区间
      await sheet.getByText(title, { exact: true }).waitFor()
      await sheet.getByText(/09:00-11:00/).first().waitFor()
    },
  },
  {
    name: 'AI 对话附件',
    async run({ page, base }) {
      await page.goto(`${base}/ai`)
      await page.getByRole('button', { name: '添加图片或文件' }).click()
      await page.getByRole('menuitem', { name: /文件/ }).waitFor()
      await page.keyboard.press('Escape')
      // 直接给隐藏的文件框塞一个文本文件（不弹系统对话框）
      await page.locator('input[type="file"][accept*=".pdf"]').setInputFiles({ name: '复习笔记.txt', mimeType: 'text/plain', buffer: Buffer.from('第一章 极限\n夹逼准则与两个重要极限') })
      const tray = page.getByLabel('待发送的附件')
      await tray.getByText('复习笔记.txt').waitFor()
      await tray.getByText(/文本 · \d+ KB/).waitFor()
      // 只发附件：演示环境没有大模型，规则引擎说明读不了附件
      await page.getByRole('button', { name: '发送', exact: true }).click()
      // 手机上电脑版的会话栏仍在页面里（隐藏），只找看得见的
      await page.getByText('看不了图片和文件').filter({ visible: true }).first().waitFor()
      await page.getByText('复习笔记.txt').filter({ visible: true }).first().waitFor()
      assert(!(await tray.isVisible().catch(() => false)), '发送后附件栏应清空')
    },
  },
  {
    name: '切换主题（深色 → 默认）',
    async run({ page, base }) {
      await page.goto(`${base}/settings`)
      const html = page.locator('html')
      // 玻璃主题的底色画在壁纸（background-image）上，颜色和图片一起比
      const lightBg = await page.evaluate(() => (({ backgroundColor, backgroundImage }) => `${backgroundColor} ${backgroundImage}`)(getComputedStyle(document.querySelector('.phone'))))
      await page.locator('[data-theme-option="dark"]').click()
      await page.waitForFunction(() => document.documentElement.dataset.theme === 'dark')
      const scheme = await html.evaluate((el) => getComputedStyle(el).colorScheme)
      assert(scheme.includes('dark'), `深色主题下 color-scheme 应为 dark，实际 ${scheme}`)
      const bg = await page.evaluate(() => (({ backgroundColor, backgroundImage }) => `${backgroundColor} ${backgroundImage}`)(getComputedStyle(document.querySelector('.phone'))))
      assert(bg !== lightBg, '深色主题下页面底色没有变化')
      // 刷新后仍是深色（本地 + 账号都已保存）
      await page.waitForTimeout(500)
      await page.reload()
      await page.waitForFunction(() => document.documentElement.dataset.theme === 'dark')
      await page.locator('[data-theme-option="default"]').click()
      await page.waitForFunction(() => document.documentElement.dataset.theme === 'default')
      await page.waitForTimeout(500)
    },
  },
  {
    name: '快捷键',
    only: 'desktop',
    async run({ page, base }) {
      await page.goto(`${base}/today-task`)
      await page.getByPlaceholder('搜索任务：标题、科目、备注').waitFor()
      await page.locator('body').click({ position: { x: 5, y: 5 } })
      await page.keyboard.press('Shift+Slash')
      await page.getByRole('dialog', { name: '键盘快捷键' }).waitFor()
      await page.keyboard.press('Escape')
      await page.getByRole('dialog', { name: '键盘快捷键' }).waitFor({ state: 'detached' })
      await page.keyboard.press('g')
      await page.keyboard.press('c')
      await page.waitForURL(/\/timetable/)
      await page.keyboard.press('Control+k')
      await page.waitForURL(/\/today-task/)
      await page.waitForFunction(() => document.activeElement?.getAttribute('aria-label') === '搜索任务')
      // 输入框里按 g、c 不应跳转
      await page.keyboard.type('gc')
      await page.waitForTimeout(300)
      assert(page.url().includes('/today-task'), '在输入框里按键不应触发快捷键')
      await page.keyboard.press('Escape')
    },
  },
  {
    name: '断网可看',
    async run({ page, base, context }) {
      const nav = (label) => page.getByRole('link', { name: label }).filter({ visible: true }).first().click()
      // 先在线访问一次日程（页面代码载入、接口数据写入离线缓存），再回到任务页。
      // 开发服务器没有 Service Worker，页面代码只能靠这一次载入；正式部署由 sw.js 预缓存。
      await page.goto(`${base}/today-task`)
      await page.getByPlaceholder('搜索任务：标题、科目、备注').waitFor()
      await nav('日程')
      await page.waitForURL(/\/view/)
      await page.waitForTimeout(800)
      await nav(/^任务/)
      await page.waitForURL(/\/today-task/)
      await page.waitForTimeout(300)
      await context.setOffline(true)
      try {
        // 前端路由切到日程：接口失败，应返回缓存数据并显示离线横幅
        await nav('日程')
        await page.waitForURL(/\/view/)
        await page.getByText('网络已断开，正在显示离线数据').waitFor()
        // 离线写操作：给出提示
        await nav(/^任务/)
        await page.getByRole('button', { name: '添加任务' }).first().click()
        const sheet = page.getByRole('dialog')
        await sheet.getByLabel('一句话添加任务').fill('离线时新建')
        await sheet.getByRole('button', { name: '添加任务' }).click()
        await page.getByText(/离线状态下无法保存/).first().waitFor()
      } finally {
        await context.setOffline(false)
      }
      await page.keyboard.press('Escape')
      // 恢复联网后浏览器的 online 事件会自动探测并隐藏横幅；还在的话点「重试」
      const retry = page.getByRole('button', { name: '重试' })
      if (await retry.isVisible().catch(() => false)) await retry.click().catch(() => {})
      await page.getByText('网络已断开').waitFor({ state: 'detached' })
    },
  },
  {
    name: '退出登录',
    async run({ page, base }) {
      await page.goto(`${base}/profile`)
      await page.getByText('退出登录', { exact: true }).click()
      await confirmDialog(page, '退出')
      await page.waitForURL(/\/login/)
      const leftovers = await page.evaluate(() => Object.keys(localStorage).filter((k) => k.startsWith('offline:')).length)
      assert(leftovers === 0, `退出后仍有 ${leftovers} 条离线缓存`)
    },
  },
]
