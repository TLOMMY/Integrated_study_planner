<div align="center">

<img src="Frontend/public/icons/icon-192.png" width="96" alt="学业管家" />

# 学业管家 · Integrated Study Planner

**课表 · 待办 · 专注 · 成长 一体化的大学生学习规划系统**

网页版 · Windows 客户端 · Android 客户端　|　域名：`xueyeguanjia.com`

[中文](#中文) · [English](#english)

<img src="docs/screenshots/desktop-home.png" width="860" alt="电脑端首页" />

</div>

---

<a id="中文"></a>

## 中文

### 项目简介

学业管家是面向大学生的学习规划系统。它以课表为基础，把课程安排、学习任务、专注计时、学习激励与 AI 规划统一在同一个账号和同一份数据中：课表决定可用时间，AI 在空闲时段内安排学习任务，专注时长记录到具体任务上，完成情况实时转化为经验值、等级与连续学习天数。

### 现有应用的局限

| 应用类型 | 常见局限 |
|---|---|
| 课程表类应用 | 只记录上课时间，不知道课余时间用来做什么；无法把复习计划与课表关联 |
| 通用待办清单 | 不了解课程安排，任务时间需要手动避开上课时段；缺少面向学习的统计与反馈 |
| 学习打卡、激励类应用 | 激励与真实学习任务脱节，打卡数据无法反映课程与计划的完成情况 |
| AI 对话助手 | 不了解个人课表与已有安排，给出的计划无法直接执行，需要手动誊抄 |

学生通常需要在多个应用之间来回切换、重复录入，数据彼此割裂。

### 学业管家的完整功能

**课表管理**
- 节次网格课表，按教学周切换，支持单双周与不连续周（如 `1-3周,18周`）；课程按学科分色，课名用墨色、教室用学科深色
- 课程时间冲突检测，自定义开学日期、总周数与每节课时间
- 三种导入方式：教务系统网页（正方、强智、青果等常见格式，Android 客户端可在内置浏览器里登录后一键导入）、Excel 课表文件、图片或 PDF 经大模型识别；课表上印有节次时间时可一并更新
- 课前 10 分钟提醒
- 课表导出为图片；生成分享码，同学输入后即可导入同一份课表
- 考试倒计时：记录考试日期与起止时间，临近时提醒，并可由 AI 按剩余天数排出复习计划
- 导入考试安排：粘贴教务通知的文字，或上传 Excel、保存的网页、PDF、截图，一次导入整学期的考试；表格和文字直接读取，不使用 AI 次数，已添加过的考试自动跳过
- 多套课表：可新建、重命名、切换与整套删除（如主修、辅修、不同学期），导入时可选择导入为新课表

**任务与日程**
- 日程页：按时间比例排布的时间轴，课程、任务与空闲时段一目了然；顶部显示正在上或下一节课、近期考试
- 一键排今天：在本地把待办和 14 天内的考前复习排进今天的空闲时间，不使用 AI 次数；先以虚线预览，可逐项去掉，确认后加入并可撤销
- 点空闲时段即可快速新建任务，时长按空闲长度给出建议
- 任务页分今天、即将、收集箱（未定日期）、已完成四个视图，逾期任务一键移到今天
- 四级优先级、重复任务（每天、工作日、每周）、未定时间的全天任务
- 标签、清单分组、子任务清单与单独的提醒时间；备注中的网址可直接点击打开
- 按标题、科目、备注搜索全部任务，支持课程简称（如搜"高数"可找到"高等数学"）；多选后批量删除或修改日期
- 日、周、月三种日程视图；电脑端可在日视图拖动任务改时间，在周视图与月视图中拖动改期

**专注计时**
- 番茄钟可关联具体任务，预设时长与自定义时长（1–180 分钟）
- 基于时间戳计时，切换页面、锁屏或刷新不影响准确性；提前结束按实际分钟记录
- 白噪音、粉红噪音、棕噪音与雨声；防切出提醒记录专注期间切出页面的次数，整轮没切出额外奖励经验值；严格模式下切出超过 10 秒自动暂停；同一账号在多台设备间同步进行中的专注
- 我的音乐：导入本地 mp3、wav、ogg、m4a、flac 歌曲并管理歌单（排序、循环、随机），随专注开始与暂停；歌曲只保存在本设备

**成长激励**
- 经验值与等级、连续学习天数及断签提醒、每日专注目标
- 打卡规则：当天专注满 5 分钟或完成 1 个任务即算打卡，首页与成长页显示今日是否已打卡
- 断签保护卡：连续学习每满 7 天获得 1 张，漏学一天时自动补上
- 15 项成就、本周经验值排行榜、学习热力图、近 7 天与近 30 天统计、科目时长分布
- 每周学习报告：专注、任务与科目数据及与上周的对比，并附 AI 复盘建议
- 学习小组：通过邀请码加入，查看组内本周学习情况
- 奖励按"用户、原因、对象"唯一记账，重复操作不会重复计分，撤销完成会相应扣回

**AI 学习助手**
- 以对话方式工作：先读取课表、已有任务与空闲时段，信息不足时主动追问，再给出方案
- 可新建学习任务、添加课程，修改或删除已有的任务与课程；所有改动先以卡片形式展示，确认后才写入，删除后可撤销
- 导入前可逐项修改日期与时间；逐条导入，失败的条目单独说明原因（如与课程时间冲突）
- 支持语音输入；AI 生成的内容统一标注"AI 生成"
- 发送附件：图片、PDF、Word、PPT、表格与文本，可拖进对话区或直接粘贴截图；图片先由视觉模型读成文字，只能读文字的模型也能讨论图片内容；附件里的文字只作为资料，不会被当作指令执行
- 可联网搜索 B 站等平台的课程视频，链接写入任务备注
- 上传讲义（PDF、PPT、Word、文本）生成章节大纲，并据此排出复习计划
- AI 排出的任务可以不定日期，先放进收集箱，之后再排
- 保存多个对话，可随时切换与继续；无模型时由本地规则引擎完成规划
- 支持任何 OpenAI 兼容模型（DeepSeek、通义千问、Kimi、智谱、Ollama 等），密钥加密保存；可选择思考深度
- 使用服务器提供的 DeepSeek 时可选择 V4.1 Flash（快）或 V4 Pro（强），每人每日有使用次数上限；添加自己的模型 Key 不受限制
- 按学习时段偏好排程：根据近 60 天专注记录自动判断，也可自定义优先时段、避开时段与单次时长

**学习计划**
- 手动创建或由 AI 生成，显示进度与专注时长
- 进行中、已完成、已归档三种状态；删除的计划进入回收站，30 天内可恢复，支持多选恢复、彻底删除与一键清空

**账号与安全**
- 邮箱注册登录、演示账号；邮箱验证码验证与找回密码
- 绑定邮箱与手机号、修改密码、退出其他设备
- 连续输错密码 5 次锁定 10 分钟；修改密码后其他设备上的登录立即失效
- 导出全部个人数据、注销账号
- 注册时须同意用户协议与隐私政策，两份文件可随时在应用内查看

**问题反馈与管理后台**
- 用户在设置中提交反馈，可查看处理进度与管理员回复
- 管理员看板：用户与活跃统计、AI 用量统计、反馈处理、前端错误记录；可调整每人每日 AI 使用上限；仅指定的管理员账号可以进入

**新手引导与帮助**
- 新账号首次登录时显示分步新手教程，可随时重新查看
- 使用手册：按功能分节、可搜索；列出本地规则引擎能识别的输入写法与例句，界面中相关位置可一键跳转

**个性化与多端**
- 七种主题：默认（暖白与珊瑚色，玻璃质感）、深色（暖调深底）、跟随系统，以及晨光杏桃、雾松青、夜读靛、赤陶纸四种玻璃质感主题；主题随账号同步
- 降低透明度与增强对比度两项无障碍选项
- 手机、平板、电脑自适应布局；电脑端为侧边栏与多栏布局，支持键盘快捷键与作为独立窗口安装（PWA）
- 断网时显示提示，已加载的页面仍可查看
- Windows 客户端与 Android 客户端，与网页版连接同一服务器，账号数据实时一致；客户端内可切换服务器地址

### 功能截图

| 课表 | 周视图 |
|---|---|
| <img src="docs/screenshots/desktop-timetable.png" alt="课表" /> | <img src="docs/screenshots/desktop-week.png" alt="周视图" /> |
| **AI 学习规划** | **从教务系统网页导入课表** |
| <img src="docs/screenshots/desktop-ai.png" alt="AI 学习规划" /> | <img src="docs/screenshots/desktop-import.png" alt="课表导入" /> |
| **成长统计** | **设置** |
| <img src="docs/screenshots/desktop-stats.png" alt="成长统计" /> | <img src="docs/screenshots/desktop-settings.png" alt="设置" /> |

**主题**

| 晨光杏桃 | 雾松青 |
|---|---|
| <img src="docs/screenshots/theme-apricot-dawn.png" alt="晨光杏桃主题" /> | <img src="docs/screenshots/theme-mist-pine.png" alt="雾松青主题" /> |
| **夜读靛** | **赤陶纸** |
| <img src="docs/screenshots/theme-night-indigo.png" alt="夜读靛主题" /> | <img src="docs/screenshots/theme-terracotta-paper.png" alt="赤陶纸主题" /> |

<details>
<summary>手机端截图</summary>

| 今日 | 课表 | 日程 | 专注 | 成长 | AI |
|---|---|---|---|---|---|
| <img src="docs/screenshots/mobile-home.png" width="150" /> | <img src="docs/screenshots/mobile-timetable.png" width="150" /> | <img src="docs/screenshots/mobile-day.png" width="150" /> | <img src="docs/screenshots/mobile-focus.png" width="150" /> | <img src="docs/screenshots/mobile-stats.png" width="150" /> | <img src="docs/screenshots/mobile-ai.png" width="150" /> |

</details>

### 版本迭代

> 正式版本从 1.0 开始。1.0 之前的三个阶段为内部测试版本，用于开发过程中的功能迭代与验证。

**内部测试一 · 基础模块**
- 后端 FastAPI 框架与 SQLite 数据库设计
- 教务 Excel 课表解析、PDF 章节提取与导入接口
- 学习任务与学习计划的基础接口
- 接入 DeepSeek 生成学习计划
- Vue 3 前端页面框架

**内部测试二 · 系统重构与联动**
- 统一接口协议 `{code, message, data}`，JWT 鉴权与用户数据隔离，前后端接口契约测试
- 课表支持教学周、单双周、冲突检测，自动识别开学日期与总周数
- 任务视图、优先级、重复任务、自然语言快速添加
- 番茄钟专注计时，专注时长记录到任务
- 经验值、等级、连续打卡、成就、排行榜与学习热力图
- AI 规划改为读取课表、按空闲时段排程，先生成草稿、确认后导入；无模型时使用规则引擎
- 日、周、月日程视图；旧数据库启动时自动升级

**内部测试三 · 智能化与多端**
- AI 支持自定义 OpenAI 兼容模型；回复分为学习建议与结构化计划，可按天导入；10 轮对话记忆与日期范围识别
- 课表新增教务系统网页导入与图片、PDF 的 AI 识别导入
- 学习时段偏好设置，AI 排程优先安排习惯时段
- 设置页：绑定邮箱与手机号、修改密码、退出其他设备、数据导出、注销账号、问题反馈
- 任务搜索与批量操作；学习计划回收站与归档
- 登录失败锁定、修改密码后旧凭证失效
- 电脑端多栏布局与 PWA 安装；Windows 与 Android 客户端

**1.0 · 首个正式版本：AI 助手与体验完善**
- AI 改为对话式助手：读取课表与任务后再回答，信息不足时追问；可新建任务、添加课程、修改已有安排，改动确认后写入
- AI 方案导入前可逐项改时间，逐条导入并说明失败原因；联网搜索课程视频；讲义生成大纲与复习计划；多对话保存
- 任务标签、清单、子任务与提醒时间；周视图与月视图拖动改期
- 考试倒计时、课表导出图片与分享码导入
- 白噪音、切出次数统计、多设备专注同步；断签保护卡、科目分布、每周学习报告、学习小组
- 邮箱验证码与找回密码；反馈处理进度与管理员回复；管理员看板与前端错误记录
- 七种主题与无障碍选项、键盘快捷键、断网提示；端到端测试

**1.1 · 功能完善与上线准备**
- 多套课表：新建、重命名、切换、整套删除，导入与分享码导入均可选择导入为新课表
- AI 助手可删除任务与课程，确认后执行并可撤销；导入前修改日期不再被打断；AI 生成内容统一标注
- 服务器 DeepSeek 可选 V4.1 Flash 或 V4 Pro；图片与 PDF 课表识别关闭思考模式，识别时间从约一分钟缩短到数秒，失败时说明原因
- 任务搜索与联网搜索支持课程简称；打卡规则明确为专注满 5 分钟或完成 1 个任务
- 我的音乐与歌单、语音输入、新手教程、使用手册
- 上线准备：每人每日 AI 用量上限与后台统计、用户协议与隐私政策、备案号展示、介绍下载页、持续集成、备份恢复与故障告警，登录锁定与限流记录重启后不丢失

**1.2 · 界面改版与智能排程**
- 界面改版：默认主题换成暖白与珊瑚色并保留玻璃质感，深色主题改为暖调深底；底部导航改为日程、课表、AI、任务、成长，中间的 AI 按钮打开快捷面板
- 日程页改为按时间比例排布的时间轴，显示正在上或下一节课与近期考试；点空闲时段快速新建任务；电脑端拖动任务改时间
- 一键排今天：本地计算，把待办和考前复习排进空闲时间，确认后加入，可撤销
- 任务页新增收集箱，AI 排出的任务与学习计划可以不定日期
- 课表按学科分色；识别课表时可一并读出节次时间；Android 客户端可在内置浏览器里登录教务系统后一键导入课表
- 导入考试安排：粘贴文字或上传表格、网页、PDF、截图，考试新增结束时间
- AI 对话可发送图片、PDF、Word、PPT 与表格；讲义大纲支持 PPT、Word 与文本；服务器配置视觉模型后，所选模型不能看图时自动改用它识别
- 专注严格模式与"整轮没切出"奖励；打卡动效与升级动效
- 修复 Android 客户端系统通知与语音输入失效的问题；安卓安装包同时使用 v1、v2、v3 签名
- 运维：数据库每日备份同时上传到腾讯云对象存储

**1.3 · 少填一点，识别更准**
- 一句话添加：任务、课程、考试都能用一行文字添加，需要时再展开完整表单；在课表空格上点一下或拖动节次即可新建课程
- 日程页：手机端左右滑动切换日期和周次，带过渡动画；电脑端日程铺满窗口，右侧列出未定日期的任务，可直接拖到时间轴排进当天
- 考试导入：Excel 的日期单元格、合并单元格、周次与星期列、上下午时间直接按表格读取；可同时选择多个班级，同一班级的不同写法自动归为一类；AI 识别出的日期会按原文校正
- 课表导入：文字版 PDF 先按表格结构读取，识别更准
- 讲义大纲：AI 整理每章要掌握的知识点，复习按难度分配时间
- 自定义头像，存储在腾讯云对象存储
- 专注：可选熄屏也算切出；Android 客户端锁屏显示倒计时；番茄钟背景提亮
- 语音输入在当前网络无法使用时自动隐藏麦克风按钮
- 修复学期设置里开学日期与总周数输入框重叠、AI 对话附件按钮无响应等问题

**1.4 · 推迟有预警，成就更耐玩**
- 一键推迟：今天稍后、明天或选日期，自动找不冲突的空闲时段，不晚于最晚截止日；任务详情能看到推迟记录
- 修复逾期任务移到今天、批量改日期后时间重叠的问题：原来的时间空着就保留，否则依次排开，当天排不下的会询问是否排到明天
- 计划健康度：推迟变多、任务堆积或截止前排不下时提示，可以让 AI 重新规划、自动分散到截止日前、把不急的任务移到收集箱
- 回归三步：断签或几天没学之后，专注 10 分钟、完成 1 个小任务、看一眼本周安排，断签后 2 天内完成还能接上连续记录
- 成就改为系列分阶（专注、学习天数、守时、计划、坚持、应考），新增隐藏成就、获得人数、"下一个目标"，可以挑 3 个成就展示给小组同学
- 任务新增地点，显示在日程和任务卡片上；学习计划可以关联考试
- 完成任务算打卡时，任务要创建满 10 分钟、预计 10 分钟以上；断签保护卡最多存 2 张
- 周榜改按本周有效专注分钟排名（专注时长以服务器计时为准，离线补交的不计入），显示"比上周的自己"和 5 / 10 小时周徽章，可以退出周榜
- 每日任务：每天三项小任务，做完开宝箱；另有月度挑战（比上个月多一成）和学期限定成就
- 等级称号排到 Lv.60，沿途解锁头像框、两款白噪音（海浪、炉火）和三款主题（墨竹、金榜、星河）
- 完成任务的经验按预计时长计算，每天前 6 个全额；学习计划的经验按计划内的专注时长计算
- 30 天内免登录（登录时勾选）；添加考试时按科目自动填写名称；今日目标卡片可查看说明并直接修改

### 本地运行

环境要求：Python 3.11 及以上，Node.js 20 及以上，Git。

#### Windows 一键下载与配置（PowerShell）

以下命令在 Windows PowerShell 中逐段复制执行，即可从零下载代码、安装依赖并启动。

**1. 安装环境**（已安装可跳过；装完后关闭并重新打开 PowerShell，使新命令生效）

```powershell
winget install --id Git.Git -e
winget install --id Python.Python.3.12 -e
winget install --id OpenJS.NodeJS.LTS -e
```

**2. 下载代码**（默认放在 `D:\xueyeguanjia`，可自行修改路径）

```powershell
git clone https://github.com/TLOMMY/Integrated_study_planner.git D:\xueyeguanjia
cd D:\xueyeguanjia
```

无法访问 GitHub 时，可在仓库页面点击 Code → Download ZIP，解压后在解压目录中打开 PowerShell，从第 3 步继续。

**3. 安装依赖**（只需执行一次）

```powershell
python -m venv "Backend+AI-interface\.venv"
& "Backend+AI-interface\.venv\Scripts\python.exe" -m pip install -r "Backend+AI-interface\requirements.txt"
npm install --prefix Frontend
```

下载缓慢时，可在 pip 命令末尾加上 `-i https://pypi.tuna.tsinghua.edu.cn/simple`，在 npm 命令末尾加上 `--registry=https://registry.npmmirror.com`。

**4. 启动**（每次使用时在项目目录执行，会打开两个窗口分别运行后端与前端）

```powershell
$root = (Get-Location).Path
Start-Process powershell -WorkingDirectory "$root\Backend+AI-interface" -ArgumentList '-NoExit', '-Command', '.\.venv\Scripts\python.exe -m uvicorn main:app --reload'
Start-Process powershell -WorkingDirectory "$root\Frontend" -ArgumentList '-NoExit', '-Command', 'npm run dev'
Start-Sleep 6; Start-Process http://localhost:5173
```

浏览器会自动打开 <http://localhost:5173>。关闭这两个窗口即停止运行。

**更新到最新版本**：在项目目录执行 `git pull`，再重新执行第 3 步与第 4 步。

**用手机访问电脑上运行的版本**：手机与电脑连接同一 Wi‑Fi，把第 4 步中的 `npm run dev` 改为 `npm run dev -- --host`，然后在手机浏览器打开 `http://电脑的IP:5173`（电脑 IP 可用 `ipconfig` 查看 IPv4 地址）。Windows 与 Android 客户端可在登录页的服务器设置中填写同一地址。

#### 手动启动（macOS / Linux 或已有环境）

```bash
# 后端：http://127.0.0.1:8000，接口文档 http://127.0.0.1:8000/docs
cd Backend+AI-interface
python -m venv .venv
.venv\Scripts\activate            # macOS / Linux：source .venv/bin/activate
pip install -r requirements.txt
python -m uvicorn main:app --reload

# 前端：http://localhost:5173（/api 自动转发到后端）
cd Frontend
npm install
npm run dev
```

打开 <http://localhost:5173>，点击「一键体验演示账号」即可查看预置的课表、计划、学习记录与排行榜（`demo@example.com` / `demo123456`）。

如需使用大模型，在 `Backend+AI-interface/.env` 中配置 `DEEPSEEK_API_KEY`（配置项参考 `deploy/backend.env.example`），或登录后在「AI 规划 → 设置」中添加模型。未配置时由本地规则引擎完成规划。

### 打包客户端

```bash
# Windows：在 desktop/dist/ 生成安装版与免安装版 exe
cd desktop
npm install
npm run dist

# Android：需要 JDK 21 与 Android SDK（platform 36、build-tools 36）
cd Frontend
npm run build
npx cap sync android
cd android
gradlew assembleRelease
```

### 项目结构

```
Backend+AI-interface/   后端：FastAPI + SQLAlchemy 2 + SQLite
  app/api/routes/       认证、用户、任务、课表、导入、专注统计、学习计划与 AI、模型设置、反馈
  app/services/         课表与周次、课表解析、任务、成长激励、日程聚合、学习偏好
  app/ai/               AI 助手（对话、工具调用、方案校验）、空闲时段排程、模型客户端、联网搜索、图片与 PDF 识别
  tests/                后端测试
Frontend/               前端：Vue 3 + Vite + Pinia + Tailwind CSS
  src/themes/           主题配色
  android/              Android 客户端工程（Capacitor）
desktop/                Windows 客户端（Electron）
e2e/                    端到端测试（电脑与手机尺寸）
deploy/                 服务器部署、备份恢复、健康检查与介绍下载页
.github/workflows/      持续集成（推送后自动运行测试与构建）
docs/                   功能截图与数据库设计文档
data-import/            课表解析原型与示例课表
```

### 测试

```bash
cd Backend+AI-interface && python -m pytest     # 后端 370 个用例，使用临时数据库，不访问外网
cd Frontend && npm test                          # 前端 66 个单元测试
cd Frontend && npm run build                     # 生产构建
cd e2e && npm install && npm test                # 端到端测试，使用本机 Edge 浏览器
```

后端测试覆盖认证与数据隔离、课表与导入、任务、成长激励、AI 助手与模型接入、账号安全、反馈与管理后台、回收站与批量操作，并包含前后端接口契约测试：前端调用的每一个接口都必须在后端存在，否则测试失败。端到端测试在电脑与手机两种尺寸下走通登录、任务、推迟、专注、日程切换、成就、导入考试安排、AI 对话附件、主题切换与断网提示等核心流程。

### 路线图

| 版本 | 状态 | 内容 |
|---|---|---|
| 内部测试一 | ✅ 已完成 | 基础模块：后端框架、课表解析、任务与计划接口、DeepSeek 接入、前端框架 |
| 内部测试二 | ✅ 已完成 | 系统重构：统一协议与鉴权、课表周次、任务体系、专注计时、成长激励、空闲时段排程 |
| 内部测试三 | ✅ 已完成 | 智能化与多端：多模型 AI、多种课表导入、学习偏好、账号安全、Windows 与 Android 客户端 |
| 1.0 | ✅ 正式版 | AI 助手与体验完善：对话式 AI 助手、任务与课表增强、专注与成长扩展、反馈与管理后台、多主题 |
| 1.1 | ✅ 正式版 | 功能完善与上线准备：多套课表、AI 删除与撤销、课表识别提速、简称搜索、音乐与语音输入、新手教程与使用手册、AI 用量上限与合规 |
| 1.2 | ✅ 正式版 | 界面改版与智能排程：珊瑚色玻璃质感界面、时间轴日程、一键排今天、收集箱、考试安排导入、AI 对话附件、异地备份 |
| 1.3 | ✅ 正式版 | 少填一点，识别更准：一句话添加、滑动切换与拖动排程、表格化考试与课表识别、多班级合并、讲义知识点、自定义头像、锁屏倒计时 |
| 1.4 | ✅ 正式版 | 推迟有预警，成就更耐玩：一键推迟、改期不重叠、计划健康度与自动分散、回归三步、系列与隐藏成就、成就展示、任务地点、专注周榜、每日任务、等级称号 |

### 团队

璞玉计划项目小组

---

<a id="english"></a>

## English

### Overview

XueYeGuanJia is a study planning system for university students. Built around the class timetable, it brings courses, study tasks, focus sessions, motivation and AI planning into a single account and a single data set: the timetable defines available time, the AI schedules study tasks into free slots, focus time is recorded against specific tasks, and progress is converted into experience points, levels and study streaks in real time.

### Limitations of existing apps

| App category | Common limitations |
|---|---|
| Timetable apps | Record class times only; no link between free time and revision plans |
| General to-do lists | Unaware of the class schedule, so tasks must be manually kept clear of lectures; no study-oriented statistics |
| Habit and motivation apps | Rewards are detached from real study tasks; streaks do not reflect course or plan progress |
| AI chat assistants | Do not know the user's timetable or existing commitments; plans cannot be executed directly and must be copied by hand |

Students typically switch between several apps, re-enter the same information and end up with fragmented data.

### Features

**Timetable**
- Period-grid timetable by teaching week, with odd/even and non-contiguous weeks (e.g. `1-3, 18`); courses are coloured by subject, with course names in ink and classrooms in the subject's dark shade
- Conflict detection; configurable semester start, number of weeks and period times
- Three import methods: the school's academic-affairs web pages (ZhengFang, QiangZhi, QingGuo and similar; the Android client can sign in inside a built-in browser and import in one tap), Excel files, and images or PDFs recognised by a large language model; period times printed on the timetable can be applied at the same time
- Reminders 10 minutes before class
- Export the timetable as an image; share it with a code that classmates can enter to import the same timetable
- Exam countdown: record exam dates with start and end times, get reminders as they approach, and let the AI build a revision plan for the days left
- Exam schedule import: paste the text of an exam notice, or upload an Excel file, saved web page, PDF or screenshot to add a whole semester's exams at once; tables and text are read directly without using AI calls, and exams already added are skipped
- Multiple timetables: create, rename, switch and delete whole timetables (for example a major, a minor or different semesters), and import into a new timetable

**Tasks and calendar**
- Schedule page: a proportional timeline that shows classes, tasks and free time together, with the current or next class and upcoming exams at the top
- Plan my day: fits open tasks and revision for exams in the next 14 days into today's free time, computed locally without using AI calls; suggestions appear as dashed previews that can be removed one by one, then added after confirmation and undone if needed
- Tap a free slot to create a task, with durations suggested from the length of the slot
- Today, Upcoming, Inbox (no date) and Completed views; move overdue tasks to today in one step
- Four priority levels, repeating tasks (daily, weekdays, weekly) and all-day tasks without a fixed time
- Tags, lists, checklists and per-task reminder times; web links in notes open with a click
- Search across titles, subjects and notes, including course abbreviations (searching "高数" finds "高等数学"); multi-select to delete or reschedule in bulk
- Day, week and month views; on desktop, drag tasks to change their time in the day view and their date in the week and month views

**Focus timer**
- Pomodoro sessions linked to tasks, with presets and custom durations (1–180 minutes)
- Timestamp-based timing that stays accurate across page switches, screen locks and reloads; early finishes are recorded by actual minutes
- White, pink and brown noise and rain sounds; a leave-page guard counts how often the user leaves during a session and gives bonus experience for a session with no exits; strict mode pauses the timer after 10 seconds away; an active session is synced across the user's devices
- My music: import local mp3, wav, ogg, m4a and flac songs and manage playlists (order, loop, shuffle) that start and pause with the focus session; songs are stored only on the device

**Motivation**
- Experience points and levels, study streaks with at-risk alerts, daily focus goal
- Check-in rule: a day counts when the user focuses for at least 5 minutes or completes 1 task; the home and growth pages show whether today is checked in
- Streak protection: one protection card for every 7 consecutive study days, used automatically when a day is missed
- 15 achievements, weekly leaderboard, study heatmap, 7-day and 30-day statistics, time by subject
- Weekly study report: focus, task and subject figures compared with the previous week, with an AI review
- Study groups: join with an invite code and see the group's study activity for the week
- Rewards are booked once per user, reason and target, so repeated actions never double-count and undoing a completion revokes its reward

**AI study assistant**
- Works as a conversation: reads the timetable, existing tasks and free slots first, asks follow-up questions when information is missing, then proposes a plan
- Creates study tasks, adds courses, and changes or deletes existing tasks and courses; every change is shown as a card and written only after confirmation, and deletions can be undone
- Voice input; AI-generated content is labelled "AI 生成"
- Attachments: images, PDF, Word, PowerPoint, spreadsheets and text, added from the + menu, dragged into the conversation or pasted as screenshots; images are first read into text by a vision model, so text-only models can discuss them too; text inside attachments is treated as reference material, never as instructions
- Dates and times can be edited item by item before import; items are imported one by one, and any that fail are listed with the reason (for example, a clash with a class)
- Searches the web for course videos on Bilibili and similar platforms and adds the links to the task note
- Generates a chapter outline from uploaded handouts (PDF, PowerPoint, Word, text) and builds a revision plan from it
- Tasks proposed by the AI can be left undated and go to the Inbox to be scheduled later
- Keeps multiple conversations that can be resumed at any time; a local rule engine handles planning when no model is configured
- Works with any OpenAI-compatible model (DeepSeek, Qwen, Kimi, GLM, Ollama and others) with encrypted key storage and a selectable reasoning depth
- With the server's DeepSeek, users choose V4.1 Flash (fast) or V4 Pro (strong) under a daily per-user limit; users who add their own model key are not limited
- Schedules by study-time preference, either learned from the last 60 days of focus records or set manually (preferred and avoided periods, session length)

**Study plans**
- Created manually or generated by AI, with progress and focus time
- Active, Completed and Archived states; deleted plans go to a recycle bin for 30 days, with multi-select restore, permanent deletion and empty-bin

**Account and security**
- Email sign-up and sign-in, demo account; email verification codes and password reset
- Email and phone binding, password change, sign out of other devices
- Lockout for 10 minutes after 5 failed sign-in attempts; other sessions are revoked when the password changes
- Full data export and account deletion
- Sign-up requires accepting the terms of service and privacy policy, both viewable in the app at any time

**Feedback and admin console**
- Users submit feedback from Settings and can follow its status and read replies from the maintainers
- Admin console with user and activity statistics, AI usage statistics, feedback handling and frontend error logs; the daily AI limit per user can be adjusted; only designated admin accounts can open it

**Onboarding and help**
- A step-by-step tour on a new account's first sign-in, which can be replayed at any time
- A searchable user manual organised by feature, including the input patterns and example sentences the local rule engine understands, linked from the relevant places in the interface

**Personalisation and multi-platform**
- Seven themes: Default (warm white and coral with a glass finish), Dark (warm dark tones), Follow System, and four glass-style themes (Apricot Dawn, Mist Pine, Night Indigo, Terracotta Paper); the chosen theme syncs with the account
- Accessibility options to reduce transparency and increase contrast
- Responsive layout for phones, tablets and desktops; sidebar and multi-column layout on desktop with keyboard shortcuts, installable as a standalone window (PWA)
- An offline notice appears when the connection drops, and pages already loaded remain viewable
- Windows and Android clients connected to the same server as the web app, so account data stays consistent; the server address can be changed in the client

### Screenshots

See the [Chinese section](#功能截图) above for desktop and mobile screenshots.

### Release history

> Official versions start at 1.0. The three stages before 1.0 were internal test builds, used to iterate on and verify features during development.

**Internal test 1 · Foundations**
- FastAPI backend and SQLite schema
- Excel timetable parsing, PDF chapter extraction and import endpoints
- Basic task and study-plan APIs
- DeepSeek-based plan generation
- Vue 3 frontend skeleton

**Internal test 2 · Rebuild and integration**
- Unified `{code, message, data}` protocol, JWT authentication with per-user isolation, frontend–backend API contract tests
- Teaching weeks, odd/even weeks, conflict detection, automatic semester detection on import
- Task views, priorities, repeating tasks, natural-language quick add
- Pomodoro focus timer recorded against tasks
- Experience points, levels, streaks, achievements, leaderboard and heatmap
- AI planning based on the timetable and free slots, draft-then-confirm import, rule-engine fallback
- Day, week and month views; automatic upgrade of older databases at startup

**Internal test 3 · Intelligence and multi-platform**
- Custom OpenAI-compatible models; two-part replies with per-day import; 10-turn memory and date-range recognition
- Timetable import from academic-affairs web pages and AI recognition of images and PDFs
- Study-time preferences used by the scheduler
- Settings: email and phone binding, password change, sign out of other devices, data export, account deletion, feedback
- Task search and bulk actions; recycle bin and archiving for study plans
- Sign-in lockout and session revocation on password change
- Desktop multi-column layout and PWA installation; Windows and Android clients

**1.0 · First official release: AI assistant and refinement**
- The AI becomes a conversational assistant that reads the timetable and tasks before answering and asks follow-up questions; it can create tasks, add courses and change existing entries, applied after confirmation
- Per-item time editing before import, item-by-item import with failure reasons, web search for course videos, outlines and revision plans from handouts, saved conversations
- Task tags, lists, checklists and reminder times; drag-to-reschedule in the week and month views
- Exam countdown, timetable image export and share-code import
- Ambient noise, leave-page counts and cross-device focus sync; streak protection, subject breakdown, weekly reports and study groups
- Email verification codes and password reset; feedback status and replies; admin console with frontend error logs
- Seven themes with accessibility options, keyboard shortcuts, offline notice; end-to-end tests

**1.1 · Refinement and launch readiness**
- Multiple timetables: create, rename, switch and delete whole timetables; file and share-code imports can go into a new timetable
- The AI assistant can delete tasks and courses after confirmation, with undo; editing dates before import is no longer interrupted; AI-generated content is labelled
- Choice of V4.1 Flash or V4 Pro for the server's DeepSeek; image and PDF timetable recognition runs without the reasoning mode, cutting recognition from about a minute to a few seconds, and failures explain the reason
- Course abbreviations in task search and web search; the check-in rule is set to 5 minutes of focus or 1 completed task
- My music and playlists, voice input, onboarding tour and user manual
- Launch readiness: daily per-user AI limit with admin statistics, terms of service and privacy policy, ICP filing number display, landing and download page, continuous integration, backup restore and failure alerts; sign-in lockout and rate-limit records survive restarts

**1.2 · Redesign and smarter scheduling**
- Redesign: the default theme moves to warm white and coral while keeping the glass finish, and the dark theme uses warm dark tones; the bottom navigation becomes Schedule, Timetable, AI, Tasks and Growth, with the AI button in the middle opening a quick-action panel
- The schedule page becomes a proportional timeline that shows the current or next class and upcoming exams; tap a free slot to add a task; drag tasks to change their time on desktop
- Plan my day: fits open tasks and exam revision into free time, computed locally, added after confirmation and undoable
- A new Inbox view for undated tasks; AI-proposed tasks and study plans can be left undated
- Subject colours on the timetable; timetable recognition can also read printed period times; the Android client can import a timetable in one tap from the built-in browser after signing in to the academic-affairs system
- Exam schedule import from pasted text, spreadsheets, web pages, PDFs or screenshots; exams gain an end time
- Attachments in AI conversations (images, PDF, Word, PowerPoint, spreadsheets); handout outlines support PowerPoint, Word and text; when the server has a vision model configured, it reads images whenever the selected model cannot
- Strict focus mode and a bonus for sessions with no exits; check-in and level-up animations
- Fixes system notifications and voice input in the Android client; the Android package is signed with v1, v2 and v3 schemes
- Operations: the daily database backup is also uploaded to Tencent Cloud Object Storage

**1.3 · Less typing, better recognition**
- One-line add: tasks, courses and exams can be added from a single line of text, with the full form one tap away; tap an empty timetable cell or drag across periods to create a course
- Schedule: swipe left or right on mobile to change day or week, with transitions; on desktop the schedule fills the window and lists undated tasks on the right, ready to drag onto the timeline
- Exam import: spreadsheet date cells, merged cells, week and weekday columns and am/pm times are read straight from the table; several classes can be selected at once, and different spellings of the same class are grouped; dates recognised by AI are checked against the source
- Timetable import: text-based PDFs are read by their table structure first
- Handout outlines: AI lists the key points of each chapter, and revision time follows difficulty
- Custom avatars, stored in Tencent Cloud Object Storage
- Focus: screen-off can count as leaving; the Android client shows the countdown on the lock screen; brighter pomodoro background
- The microphone button hides itself when voice input is unavailable on the current network
- Fixes the overlapping start-date and total-weeks fields in semester settings and the unresponsive attachment button in AI chat

**1.4 · Postpone with a warning, achievements that last**
- One-tap postpone: later today, tomorrow or a chosen date, placed in a free slot that does not clash, never past the task's deadline; the task shows its postpone history
- Fixes overlapping times after moving overdue tasks to today or moving tasks in bulk: the original time is kept when free, otherwise tasks are laid out one after another, and anything that does not fit asks before moving to tomorrow
- Plan health: when postponing piles up or tasks no longer fit before their deadlines, the schedule offers to re-plan with AI, spread tasks across the days before the deadline, or move low-priority tasks to the inbox
- Comeback steps: after a broken streak or a few days off, focus for 10 minutes, finish one small task and glance at the week; finishing within 2 days of the break restores the streak
- Achievements are now tiered series (focus, study days, on time, plans, streak, exam prep), with hidden achievements, how many people earned each, a "next goal" card and up to 3 achievements shown to group members
- Tasks have a location shown on the schedule and task cards; study plans can be linked to an exam
- A completed task counts as a check-in only if it was created at least 10 minutes earlier and estimated at 10 minutes or more; streak freezes cap at 2
- The weekly board now ranks by effective focus minutes this week (timed by the server; focus submitted offline is not counted), shows how you compare with last week and awards 5-hour and 10-hour weekly badges; you can leave the board
- Daily quests: three small tasks a day with a chest when all are done, plus a monthly challenge (10% more than last month) and limited achievements for each semester
- Level titles now run to Lv.60, unlocking avatar frames, two focus sounds (waves, fireplace) and three themes (Ink Bamboo, Gold List, Star River) along the way
- Task XP follows the estimated length, with full XP for the first 6 tasks each day; study plan XP follows the focus time spent inside the plan
- Stay signed in for 30 days (tick the box when signing in); new exams fill in their name from the subject; the daily goal card explains the goal and links to its setting

### Run locally

Requires Python 3.11+, Node.js 20+ and Git.

#### Windows: download and set up with PowerShell

Copy and run the blocks below in Windows PowerShell to download the code, install dependencies and start the app from scratch.

**1. Install the tools** (skip anything already installed; reopen PowerShell afterwards so the new commands are available)

```powershell
winget install --id Git.Git -e
winget install --id Python.Python.3.12 -e
winget install --id OpenJS.NodeJS.LTS -e
```

**2. Download the code** (into `D:\xueyeguanjia` by default; change the path if you like)

```powershell
git clone https://github.com/TLOMMY/Integrated_study_planner.git D:\xueyeguanjia
cd D:\xueyeguanjia
```

If GitHub is unreachable, use Code → Download ZIP on the repository page, extract it, open PowerShell in the extracted folder and continue from step 3.

**3. Install dependencies** (once)

```powershell
python -m venv "Backend+AI-interface\.venv"
& "Backend+AI-interface\.venv\Scripts\python.exe" -m pip install -r "Backend+AI-interface\requirements.txt"
npm install --prefix Frontend
```

**4. Start** (each time, from the project folder; opens one window for the backend and one for the frontend)

```powershell
$root = (Get-Location).Path
Start-Process powershell -WorkingDirectory "$root\Backend+AI-interface" -ArgumentList '-NoExit', '-Command', '.\.venv\Scripts\python.exe -m uvicorn main:app --reload'
Start-Process powershell -WorkingDirectory "$root\Frontend" -ArgumentList '-NoExit', '-Command', 'npm run dev'
Start-Sleep 6; Start-Process http://localhost:5173
```

The browser opens <http://localhost:5173>. Close the two windows to stop the app.

**Update**: run `git pull` in the project folder, then repeat steps 3 and 4.

**Open it from a phone**: connect the phone to the same Wi‑Fi, replace `npm run dev` in step 4 with `npm run dev -- --host`, and open `http://<computer IP>:5173` on the phone (find the IPv4 address with `ipconfig`). The Windows and Android clients accept the same address in the server setting on the sign-in page.

#### Manual start (macOS / Linux or an existing environment)

```bash
# Backend: http://127.0.0.1:8000, API docs at /docs
cd Backend+AI-interface
python -m venv .venv
.venv\Scripts\activate            # macOS / Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m uvicorn main:app --reload

# Frontend: http://localhost:5173 (/api is forwarded to the backend)
cd Frontend
npm install
npm run dev
```

Open <http://localhost:5173> and choose "一键体验演示账号" (demo account) to explore a pre-filled timetable, plans, study history and leaderboard (`demo@example.com` / `demo123456`).

To use a large language model, set `DEEPSEEK_API_KEY` in `Backend+AI-interface/.env` (see `deploy/backend.env.example` for all options), or add a model under AI → Settings after signing in. Without a model, the local rule engine handles planning.

### Build the clients

```bash
# Windows: installer and portable exe in desktop/dist/
cd desktop && npm install && npm run dist

# Android: requires JDK 21 and Android SDK (platform 36, build-tools 36)
cd Frontend && npm run build && npx cap sync android
cd android && gradlew assembleRelease
```

### Project layout

```
Backend+AI-interface/   Backend: FastAPI + SQLAlchemy 2 + SQLite
Frontend/               Frontend: Vue 3 + Vite + Pinia + Tailwind CSS
  android/              Android client (Capacitor)
desktop/                Windows client (Electron)
e2e/                    End-to-end tests (desktop and phone sizes)
deploy/                 Server deployment, backup restore, health checks and the landing page
.github/workflows/      Continuous integration (tests and builds run on every push)
docs/                   Screenshots and database design documents
data-import/            Timetable parsing prototypes and a sample timetable
```

### Tests

```bash
cd Backend+AI-interface && python -m pytest     # 370 backend cases, temporary database, no network access
cd Frontend && npm test                          # 66 frontend unit tests
cd Frontend && npm run build                     # production build
cd e2e && npm install && npm test                # end-to-end tests using the local Edge browser
```

Backend tests cover authentication and data isolation, timetable and import, tasks, motivation, the AI assistant and model integration, account security, feedback and the admin console, recycle bin and bulk actions, plus a contract test that fails if the frontend calls any endpoint the backend does not provide. End-to-end tests run the core flows (sign-in, tasks, postponing, focus, calendar views, achievements, exam schedule import, AI attachments, theme switching, offline notice) at desktop and phone sizes.

### Roadmap

| Version | Status | Scope |
|---|---|---|
| Internal test 1 | ✅ Done | Foundations: backend framework, timetable parsing, task and plan APIs, DeepSeek integration, frontend skeleton |
| Internal test 2 | ✅ Done | Rebuild: unified protocol and auth, teaching weeks, task system, focus timer, motivation, free-slot scheduling |
| Internal test 3 | ✅ Done | Intelligence and multi-platform: multi-model AI, multiple import methods, study preferences, account security, Windows and Android clients |
| 1.0 | ✅ Released | AI assistant and refinement: conversational AI assistant, richer tasks and timetable, focus and growth extensions, feedback and admin console, themes |
| 1.1 | ✅ Released | Refinement and launch readiness: multiple timetables, AI deletion with undo, faster timetable recognition, abbreviation search, music and voice input, onboarding and manual, AI usage limits and compliance |
| 1.2 | ✅ Released | Redesign and smarter scheduling: coral glass interface, timeline schedule, plan my day, inbox, exam schedule import, AI attachments, off-site backup |
| 1.3 | ✅ Released | Less typing, better recognition: one-line add, swipe and drag scheduling, table-aware exam and timetable recognition, class merging, handout key points, custom avatars, lock-screen countdown |
| 1.4 | ✅ Released | Postpone with a warning, achievements that last: one-tap postpone, no more overlapping reschedules, plan health and auto-spread, comeback steps, tiered and hidden achievements, achievement showcase, task locations, focus-based weekly board, daily quests, level titles |

### Team

PuYu Project Team (璞玉计划项目小组)
