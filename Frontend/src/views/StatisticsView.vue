<script setup>
import { computed, defineAsyncComponent, onActivated, onBeforeUnmount, onDeactivated, onMounted, ref, watch } from 'vue'
import { Icon } from '@iconify/vue'
import dayjs from 'dayjs'
import Heatmap from '@/components/stats/Heatmap.vue'
import CheckinRule from '@/components/stats/CheckinRule.vue'
import GoalInfo from '@/components/stats/GoalInfo.vue'
import UserAvatar from '@/components/common/UserAvatar.vue'
import Leaderboard from '@/components/stats/Leaderboard.vue'
import DailyQuests from '@/components/stats/DailyQuests.vue'
import SeasonCard from '@/components/stats/SeasonCard.vue'
import StickerBook from '@/components/stats/StickerBook.vue'
import { stickerSrc } from '@/utils/stickers'
import ProgressRing from '@/components/common/ProgressRing.vue'
import { themeColor } from '@/composables/useTheme'
import BottomSheet from '@/components/common/BottomSheet.vue'
import { useStatsStore } from '@/stores/plans'
import { useGameStore } from '@/stores/game'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'
import { useTasksStore } from '@/stores/tasks'
import { studyApi } from '@/api'
import { useRouter } from 'vue-router'
import { formatMinutes } from '@/utils/dates'

defineOptions({ name: 'StatisticsView' })

// ECharts 体积较大，单独拆包，先渲染数字卡片再加载图表
const EChart = defineAsyncComponent(() => import('@/components/stats/EChart.vue'))

const stats = useStatsStore()
const game = useGameStore()
const auth = useAuthStore()
const ui = useUiStore()
const tasks = useTasksStore()
const router = useRouter()
const sheet = ref('')
const badge = ref(null)

const d = computed(() => stats.data)
const unlocked = computed(() => d.value?.achievements.filter((a) => a.unlocked).length || 0)

// ---------------------------------------------------------------- 成就：系列 / 纪念 / 隐藏
const TIER_CLASS = ['', 'bg-flame-light text-flame', 'bg-ink-line text-ink-soft', 'bg-gold text-ink', 'bg-primary-light text-primary', 'bg-xp-light text-xp']
const tierClass = (a) => (a.unlocked ? (a.tier ? TIER_CLASS[a.tier] : 'bg-gold text-ink') : 'bg-background text-ink-mute')
const seriesRows = computed(() =>
  (d.value?.series || []).map((s) => {
    const tiers = d.value.achievements.filter((a) => a.series === s.key)
    const done = tiers.filter((a) => a.unlocked).length
    const next = tiers.find((a) => !a.unlocked) || null
    return { ...s, tiers, done, next, current: next || tiers[tiers.length - 1] }
  }),
)
const memorials = computed(() => d.value?.achievements.filter((a) => a.kind === 'memorial') || [])
const hiddenOnes = computed(() => d.value?.achievements.filter((a) => a.kind === 'hidden') || [])
const hiddenFound = computed(() => hiddenOnes.value.filter((a) => a.unlocked).length)
const progressText = (a) => (a.target ? `${a.series === 'focus' ? Math.floor(a.value / 60) : a.value} / ${a.series === 'focus' ? a.target / 60 : a.target}` : '')

// 个人主页展示位（最多 3 个，组员能看到）
const showcaseCodes = computed(() => (d.value?.showcase || []).map((s) => s.code))
const savingShowcase = ref(false)
const toggleShowcase = async (a) => {
  const has = showcaseCodes.value.includes(a.code)
  if (!has && showcaseCodes.value.length >= 3) return ui.toast('最多展示 3 个成就，先移除一个', 'info')
  const codes = has ? showcaseCodes.value.filter((c) => c !== a.code) : [...showcaseCodes.value, a.code]
  savingShowcase.value = true
  try {
    const data = await studyApi.showcase(codes)
    stats.data.showcase = data.showcase
    ui.success(has ? '已从个人主页移除' : '已放到个人主页')
  } catch (error) {
    ui.fail(error)
  } finally {
    savingShowcase.value = false
  }
}

// ---------------------------------------------------------------- 等级贴纸：贴纸册与个人主页展示（最多 3 张）
const stickerKeys = computed(() => (d.value?.sticker_showcase || []).map((s) => s.key))
// 卡片上预览最近获得的 5 张（等级从高到低）
const recentStickers = computed(() =>
  (d.value?.stickers?.groups || []).flatMap((g) => g.items).filter((s) => s.unlocked).reverse().slice(0, 5),
)
const savingSticker = ref(false)
const toggleSticker = async (s) => {
  if (!s.unlocked || savingSticker.value) return
  const has = stickerKeys.value.includes(s.key)
  if (!has && stickerKeys.value.length >= 3) return ui.toast('最多展示 3 张贴纸，先取消一张', 'info')
  const keys = has ? stickerKeys.value.filter((k) => k !== s.key) : [...stickerKeys.value, s.key]
  savingSticker.value = true
  try {
    const data = await studyApi.stickerShowcase(keys)
    stats.data.sticker_showcase = data.sticker_showcase
    ui.success(has ? '已从个人主页移除' : '已贴到个人主页')
  } catch (error) {
    ui.fail(error)
  } finally {
    savingSticker.value = false
  }
}

// ---------------------------------------------------------------- 新的开始 / 回归三步
const FRESH_KEY = 'fresh-start-seen'
const freshSeen = ref(localStorage.getItem(FRESH_KEY) || '')
const fresh = computed(() => (d.value?.fresh_start && d.value.fresh_start.key !== freshSeen.value ? d.value.fresh_start : null))
const closeFresh = () => {
  // 先取 key：给 freshSeen 赋值后 fresh 会立刻重算成 null
  const key = fresh.value?.key
  if (!key) return
  freshSeen.value = key
  localStorage.setItem(FRESH_KEY, key)
}
const recovery = computed(() => (d.value?.recovery?.active ? d.value.recovery : null))
const recoveryBusy = ref('')
const runStep = async (step) => {
  if (step.done || recoveryBusy.value) return
  if (step.key === 'focus') return router.push({ name: 'focus', query: { minutes: step.minutes || 10 } })
  if (step.key === 'task') {
    if (!step.task) return router.push({ name: 'home' })
    recoveryBusy.value = 'task'
    const ok = await tasks.toggle({ ...step.task })
    recoveryBusy.value = ''
    if (ok) load()
    return
  }
  recoveryBusy.value = 'week'
  try {
    const result = await studyApi.weekViewed()
    stats.data.recovery = result.recovery
    ui.reward(result.reward)
    router.push({ name: 'view', query: { week: 1 } })
  } catch (error) {
    ui.fail(error)
  } finally {
    recoveryBusy.value = ''
  }
}

const trendOption = computed(() => ({
  grid: { top: 20, left: 4, right: 4, bottom: 4, containLabel: true },
  tooltip: { trigger: 'axis', formatter: (p) => `${p[0].name}<br/>专注 ${p[0].value} 分钟`, ...chartTooltip() },
  xAxis: { type: 'category', data: d.value.week.map((w) => w.label.replace('周', '')), axisLine: { show: false }, axisTick: { show: false }, axisLabel: { color: themeColor('chart-axis'), fontSize: 11 } },
  yAxis: { type: 'value', splitLine: { lineStyle: { color: themeColor('chart-grid') } }, axisLabel: { color: themeColor('chart-faint'), fontSize: 10 } },
  series: [
    {
      type: 'bar',
      barWidth: 16,
      data: d.value.week.map((w, i) => ({
        value: w.minutes,
        itemStyle: { borderRadius: [8, 8, 2, 2], color: i === 6 ? themeColor('primary') : themeColor('primary-soft') },
      })),
      label: { show: true, position: 'top', fontSize: 10, color: themeColor('chart-label'), formatter: (p) => (p.value ? p.value : '') },
    },
  ],
}))

// 图表配色取当前主题（themeColor 是响应式的，切换主题后 option 重算、图表重绘）
const PIE = ['chart-1', 'chart-2', 'chart-3', 'chart-4', 'chart-5', 'chart-6', 'chart-7']
const chartTooltip = () => ({ backgroundColor: themeColor('surface'), borderColor: themeColor('ink-line'), textStyle: { color: themeColor('ink') } })
const subjectOption = computed(() => ({
  tooltip: { trigger: 'item', formatter: (p) => `${p.name}<br/>${p.value} 分钟（${p.percent}%）`, ...chartTooltip() },
  series: [
    {
      type: 'pie',
      radius: ['55%', '82%'],
      center: ['50%', '50%'],
      itemStyle: { borderColor: themeColor('surface'), borderWidth: 3, borderRadius: 6 },
      label: { show: false },
      data: subjectItems.value.map((s, i) => ({ name: s.subject, value: s.minutes, itemStyle: { color: themeColor(PIE[i % PIE.length]) } })),
    },
  ],
}))

// ---------------------------------------------------------------- 科目统计（7 / 30 / 90 天）
const subjectDays = ref(30)
const subjectItems = computed(() => stats.subjects?.items || d.value?.subjects || [])
const subjectTotal = computed(() => subjectItems.value.reduce((sum, s) => sum + s.minutes, 0))
const loadSubjects = (days = subjectDays.value) => {
  subjectDays.value = days
  return stats.loadSubjects(days).catch(() => {})
}

// ---------------------------------------------------------------- 排行榜：全站 / 小组
const boardScope = ref(localStorage.getItem('board-scope') || 'all')
const activeGroupId = ref(Number(localStorage.getItem('board-group')) || null)
const activeGroup = computed(() => stats.groups.find((g) => g.id === activeGroupId.value) || stats.groups[0] || null)
const switchScope = async (scope) => {
  boardScope.value = scope
  localStorage.setItem('board-scope', scope)
  if (scope === 'group') await loadGroupBoard()
}
const loadGroupBoard = async (id = null) => {
  await stats.loadGroups().catch(() => {})
  if (id) activeGroupId.value = id
  const group = activeGroup.value
  if (!group) return
  activeGroupId.value = group.id
  localStorage.setItem('board-group', String(group.id))
  await stats.loadGroupBoard(group.id).catch(ui.fail)
}

// ---------------------------------------------------------------- 断签保护卡
const protectedRecently = computed(() => {
  const day = d.value?.streak?.last_protected
  return Boolean(day) && dayjs().diff(dayjs(day), 'day') <= 2
})
const openFreezes = async () => {
  sheet.value = 'freezes'
  await stats.loadFreezes().catch(ui.fail)
}
// 1.4 以前攒到 3 张的不收回，所以格子数取上限和持有数里大的那个
const freezeSlots = computed(() => Math.max(d.value?.streak?.freeze_max || 2, d.value?.streak?.freezes || 0))

const load = async () => {
  try {
    const data = await stats.load()
    game.apply(data)
    loadSubjects()
    if (boardScope.value === 'group') loadGroupBoard()
  } catch (error) {
    ui.fail(error, '统计加载失败')
  }
}
// 退出 / 回到周榜
const toggleOptOut = async (optOut) => {
  try {
    const board = await studyApi.boardOptOut(optOut)
    stats.leaderboard = board
    if (stats.data) stats.data.leaderboard = { ...board, entries: board.entries.slice(0, 5) }
    ui.toast(optOut ? '已退出周榜' : '已回到周榜', 'success')
  } catch (error) {
    ui.fail(error)
  }
}
// 等级奖励一览
const FRAME_RING = { wood: 'ring-[#A9825A]', bronze: 'ring-[#B87333]', silver: 'ring-[#A8B0B8]', gold: 'ring-gold', prism: 'ring-primary' }
const KIND_ICON = { frame: 'lucide:circle-user-round', noise: 'lucide:audio-lines', theme: 'lucide:palette' }
const openBoard = async () => {
  sheet.value = 'board'
  await stats.loadLeaderboard().catch(ui.fail)
}

// ---------------------------------------------------------------- 排行榜实时刷新
// 页面可见时每 60 秒刷新一次榜单；切到别的页面或手机锁屏、切后台时停止。
// 在别的页面完成任务、结束专注后回到这里（onActivated）会整页重新加载，本人数据立即更新。
const BOARD_EVERY = 60 * 1000
let boardTimer = null
const refreshBoard = async () => {
  if (document.hidden || !stats.data) return
  try {
    if (boardScope.value === 'group' && activeGroup.value) await stats.loadGroupBoard(activeGroup.value.id)
    else stats.data.leaderboard = await studyApi.leaderboard().then((b) => ({ ...b, entries: b.entries.slice(0, 5) }))
    if (sheet.value === 'board') await stats.loadLeaderboard()
  } catch {
    /* 下次再试 */
  }
}
const startBoard = () => {
  clearInterval(boardTimer)
  boardTimer = setInterval(refreshBoard, BOARD_EVERY)
}
const stopBoard = () => clearInterval(boardTimer)
const onVisibility = () => {
  if (document.hidden) return stopBoard()
  refreshBoard()
  startBoard()
}
// 在这个页面上完成任务（回归三步里那一步）后也立即刷新
watch(() => tasks.version, () => stats.data && load())

onMounted(() => {
  load()
  startBoard()
  document.addEventListener('visibilitychange', onVisibility)
})
onActivated(() => {
  if (stats.data) load()
  startBoard()
  document.addEventListener('visibilitychange', onVisibility)
})
onDeactivated(() => {
  stopBoard()
  document.removeEventListener('visibilitychange', onVisibility)
})
onBeforeUnmount(() => {
  stopBoard()
  document.removeEventListener('visibilitychange', onVisibility)
})
</script>

<template>
  <div class="scrollbar-hide h-full overflow-y-auto px-5 pb-24 pt-[calc(var(--safe-top)+16px)] lg:px-10 lg:pb-10 lg:pt-8">
   <div class="desk-page">
    <header class="flex items-center justify-between">
      <h1 class="text-[22px] font-black text-ink">成长</h1>
      <RouterLink to="/profile" class="flex items-center gap-2 rounded-full bg-surface py-1 pl-1 pr-3 shadow-soft">
        <UserAvatar :user="auth.user" class="h-8 w-8 rounded-full bg-primary-light text-lg" :class="d?.level?.frame && ['ring-2', FRAME_RING[d.level.frame]]" :title="d?.level?.frame ? '等级头像框' : undefined" />
        <span class="text-xs font-bold text-ink">{{ auth.displayName }}</span>
      </RouterLink>
    </header>

    <div v-if="stats.loading" class="mt-4 space-y-3"><div class="skeleton h-40" /><div class="skeleton h-28" /><div class="skeleton h-48" /></div>

    <div v-else-if="d" class="lg:mt-5 lg:grid lg:grid-cols-2 lg:gap-4">
      <!-- 新的开始：周一、月初、开学、考试结束、隔了很久回来；只说现在，不提过去 -->
      <section v-if="fresh && !recovery" class="mt-4 flex items-center gap-3 rounded-3xl bg-primary-light px-4 py-3.5 lg:order-first lg:col-span-2 lg:mt-0">
        <span class="flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl bg-surface text-primary"><Icon icon="lucide:sunrise" width="20" /></span>
        <span class="min-w-0 flex-1">
          <span class="block text-sm font-black text-ink">{{ fresh.title }}</span>
          <span class="block text-[11px] text-ink-soft">{{ fresh.text }}</span>
        </span>
        <RouterLink :to="{ name: 'view', query: { autoplan: 1 } }" class="chip chip-active shrink-0" @click="closeFresh">排一下今天</RouterLink>
        <button class="flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-ink-mute hover:bg-surface" type="button" aria-label="知道了" @click="closeFresh"><Icon icon="lucide:x" width="16" /></button>
      </section>

      <!-- 回归三步 -->
      <section v-if="recovery" class="card mt-4 p-4 lg:order-first lg:col-span-2 lg:mt-0">
        <div class="flex items-start justify-between gap-3">
          <div class="min-w-0">
            <h2 class="section-title flex items-center gap-1.5"><Icon icon="lucide:footprints" width="16" class="text-primary" />{{ recovery.completed ? '回归三步完成了' : '回归三步' }}</h2>
            <p class="mt-0.5 text-xs text-ink-soft">{{ recovery.completed ? '欢迎回来，按自己的节奏继续就好' : recovery.text }}</p>
          </div>
          <span class="num shrink-0 rounded-full bg-primary-light px-2.5 py-1 text-xs font-black text-primary">{{ recovery.done_count }}/{{ recovery.steps.length }}</span>
        </div>
        <ol v-if="!recovery.completed" class="mt-3 space-y-2">
          <li v-for="(step, i) in recovery.steps" :key="step.key">
            <button
              type="button"
              class="flex w-full items-center gap-3 rounded-2xl px-3 py-2.5 text-left transition"
              :class="step.done ? 'bg-success-light' : 'bg-background hover:bg-primary-light/60'"
              :disabled="step.done || Boolean(recoveryBusy)"
              @click="runStep(step)"
            >
              <span class="num flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-xs font-black" :class="step.done ? 'bg-success text-on-success' : 'bg-surface text-ink-soft'">
                <Icon v-if="step.done" icon="lucide:check" width="14" /><template v-else>{{ i + 1 }}</template>
              </span>
              <span class="min-w-0 flex-1">
                <span class="block text-sm font-bold" :class="step.done ? 'text-success' : 'text-ink'">{{ step.title }}</span>
                <span class="block truncate text-[11px] text-ink-mute">{{ step.hint }}</span>
              </span>
              <Icon v-if="recoveryBusy === step.key" icon="lucide:loader-circle" width="16" class="shrink-0 animate-spin text-ink-mute" />
              <Icon v-else-if="!step.done" icon="lucide:chevron-right" width="16" class="shrink-0 text-ink-mute" />
            </button>
          </li>
        </ol>
        <p class="mt-3 text-[11px] leading-5 text-ink-mute">
          <template v-if="recovery.completed">
            {{ recovery.xp ? `获得 ${recovery.xp} XP` : '' }}{{ recovery.repair.repaired_days ? '，断掉的连续记录已经接上' : '' }}
          </template>
          <template v-else>
            做完三步得"重新出发"徽章{{ recovery.xp ? ` 和 ${recovery.xp} XP` : '' }}<template v-if="recovery.repair.possible">，还能把连续记录接上（每月 1 次）</template>。
            <RouterLink :to="{ name: 'view', query: { spread: 1 } }" class="font-bold text-link">排得太满？自动分散</RouterLink>
          </template>
        </p>
      </section>
      <!-- 等级 -->
      <section class="mt-4 rounded-[28px] bg-primary p-5 text-on-primary shadow-lift lg:mt-0 lg:order-1">
        <div class="flex items-center justify-between">
          <div>
            <p class="text-xs opacity-80">当前等级</p>
            <p class="num mt-0.5 text-4xl font-black">Lv.{{ d.level.level }}</p>
            <p class="mt-1 flex items-center gap-1 text-sm font-bold">
              {{ d.level.title }}
              <span v-if="d.level.stars" class="flex text-gold" :aria-label="`${d.level.stars} 星`"><Icon v-for="n in d.level.stars" :key="n" icon="lucide:star" width="12" /></span>
            </p>
          </div>
          <div class="text-right">
            <p class="num text-2xl font-black">{{ d.level.total_xp }}</p>
            <p class="text-[10px] opacity-80">累计 XP</p>
          </div>
        </div>
        <div class="mt-4 h-2.5 overflow-hidden rounded-full bg-on-primary/20">
          <div class="h-full rounded-full bg-on-primary transition-all duration-700" :style="{ width: `${d.level.progress}%` }" />
        </div>
        <p class="num mt-1.5 text-right text-[11px] opacity-80">再获得 {{ d.level.xp_for_next - d.level.xp_in_level }} XP 升到 Lv.{{ d.level.level + 1 }}</p>
        <button v-if="d.level_unlocks" type="button" class="mt-2 flex w-full items-center gap-2 rounded-2xl bg-on-primary/15 px-3 py-2 text-left text-xs" @click="sheet = 'levels'">
          <Icon icon="lucide:gift" width="15" class="shrink-0" />
          <span class="min-w-0 flex-1 truncate">{{ d.level.next_unlock ? `Lv.${d.level.next_unlock.level} 解锁${d.level.next_unlock.name}` : '等级奖励已全部解锁' }}<template v-if="d.level.next_title"> · Lv.{{ d.level.next_title.level }} 称号「{{ d.level.next_title.title }}」</template></span>
          <Icon icon="lucide:chevron-right" width="14" class="shrink-0 opacity-80" />
        </button>
      </section>

      <!-- 三项核心指标：统一三行（图标 42px / 数值 / 标签 + ⓘ），三张卡片的字在同一高度 -->
      <section class="mt-3 grid grid-cols-3 gap-2.5 lg:mt-0 lg:order-2">
        <div class="card stat-card">
          <span class="stat-icon"><Icon icon="lucide:flame" width="28" class="text-flame" :class="d.streak.active_today && 'animate-flicker'" /></span>
          <p class="stat-value">{{ d.streak.current }}</p>
          <p class="stat-label">连续天数<CheckinRule :streak="d.streak" align="left" /></p>
        </div>
        <div class="card stat-card">
          <span class="stat-icon">
            <ProgressRing :value="d.daily_goal.progress" :size="42" :stroke="5" color="rgb(var(--c-success))" track="rgb(var(--c-ink-line))">
              <span class="num text-[10px] font-black leading-none text-success">{{ Math.round(d.daily_goal.progress || 0) }}%</span>
            </ProgressRing>
          </span>
          <p class="stat-value">{{ d.daily_goal.done_minutes }}<small class="text-xs font-bold text-ink-mute">/{{ d.daily_goal.goal_minutes }}</small></p>
          <p class="stat-label">今日目标<GoalInfo :goal="d.daily_goal" /></p>
        </div>
        <div class="card stat-card">
          <span class="stat-icon"><Icon icon="lucide:hourglass" width="28" class="text-primary" /></span>
          <p class="stat-value">{{ (d.totals.focus_minutes / 60).toFixed(0) }}</p>
          <p class="stat-label">累计小时</p>
        </div>
      </section>

      <!-- 每日任务 + 月度挑战 / 学期限定：手机端紧跟三项指标（页面上方）；电脑端排在本周打卡、近 7 天专注之后，学习足迹之前 -->
      <DailyQuests
        v-if="d.quests"
        :quests="d.quests"
        class="mt-3 lg:mt-0 lg:order-5 lg:flex lg:flex-col lg:justify-between"
        :class="!(d.monthly || d.term) && 'lg:col-span-2'"
        @update="(q) => (stats.data.quests = q)"
      />
      <SeasonCard v-if="d.monthly || d.term" :monthly="d.monthly" :term="d.term" class="mt-3 lg:mt-0 lg:order-6" :class="!d.quests && 'lg:col-span-2'" />

      <!-- 本周打卡：电脑端和右边的近 7 天专注同高，多出来的高度均分到各块之间，底部不留空 -->
      <section class="card mt-3 p-4 lg:mt-0 lg:order-3 lg:flex lg:flex-col lg:justify-between">
        <div>
          <div class="flex items-center justify-between">
            <h2 class="section-title flex items-center gap-1">本周打卡<CheckinRule :streak="d.streak" show-status align="left" /></h2>
            <span class="text-xs font-semibold text-ink-mute">最长连续 {{ d.streak.longest }} 天</span>
          </div>
          <p class="mt-1 text-[11px] text-ink-mute">{{ d.streak.rule?.text || '当天专注满 5 分钟或完成 1 个任务即算打卡' }}</p>
        </div>
        <div class="mt-3 grid grid-cols-7 gap-1.5">
          <div v-for="day in d.streak.week" :key="day.date" class="flex flex-col items-center gap-1">
            <span
              class="flex h-9 w-9 items-center justify-center rounded-full"
              :class="day.active ? 'bg-flame text-on-flame' : day.frozen ? 'bg-primary-light text-primary' : day.is_today ? 'border-2 border-dashed border-flame/50 text-flame' : 'bg-background text-ink-mute'"
              :title="day.frozen ? '保护卡补上的一天' : undefined"
            >
              <Icon :icon="day.active ? 'lucide:flame' : day.frozen ? 'lucide:shield-check' : 'lucide:circle-dashed'" width="16" />
            </span>
            <span class="text-[10px] font-bold" :class="day.is_today ? 'text-flame' : 'text-ink-mute'">{{ day.label }}</span>
          </div>
        </div>
        <p v-if="d.streak.at_risk" class="mt-3 rounded-2xl bg-flame-light px-3 py-2 text-xs font-semibold text-flame">
          <template v-if="protectedRecently">已用保护卡保住连续记录，</template>今天还没打卡，再专注 {{ d.streak.today?.focus_needed ?? 5 }} 分钟或完成 1 个任务就能保住 {{ d.streak.current }} 天的连续记录
        </p>
        <p v-else-if="protectedRecently" class="mt-3 rounded-2xl bg-primary-light px-3 py-2 text-xs font-semibold text-primary">已用保护卡保住连续记录，继续保持</p>

        <!-- 断签保护卡 -->
        <button class="mt-3 flex w-full items-center gap-3 rounded-2xl bg-background px-3 py-2.5 text-left" type="button" @click="openFreezes">
          <span class="flex gap-1" :aria-label="`持有 ${d.streak.freezes ?? 0} 张保护卡`">
            <Icon v-for="i in freezeSlots" :key="i" icon="lucide:shield" width="18" :class="i <= (d.streak.freezes || 0) ? 'text-primary' : 'text-ink-line'" />
          </span>
          <span class="min-w-0 flex-1 text-xs">
            <span class="block font-bold text-ink">断签保护卡 {{ d.streak.freezes ?? 0 }}/{{ d.streak.freeze_max || 2 }}</span>
            <span class="block text-ink-mute">再学习 {{ d.streak.next_freeze_in ?? 7 }} 天获得 1 张，漏学一天自动补上</span>
          </span>
          <Icon icon="lucide:chevron-right" width="16" class="text-ink-mute" />
        </button>
      </section>

      <!-- 热力图 -->
      <section class="card mt-3 p-4 lg:mt-0 lg:order-7 lg:col-span-2">
        <h2 class="section-title mb-3">学习足迹</h2>
        <Heatmap :heatmap="d.heatmap" />
      </section>

      <!-- 趋势 -->
      <section class="card mt-3 p-4 lg:mt-0 lg:order-4">
        <div class="flex items-center justify-between">
          <h2 class="section-title">近 7 天专注</h2>
          <span v-if="d.week_change !== null" class="flex items-center gap-0.5 rounded-full px-2 py-0.5 text-[11px] font-black" :class="d.week_change >= 0 ? 'bg-success-light text-success' : 'bg-danger-light text-danger'">
            <Icon :icon="d.week_change >= 0 ? 'lucide:trending-up' : 'lucide:trending-down'" width="13" />{{ Math.abs(d.week_change) }}%
          </span>
        </div>
        <p class="mt-0.5 text-xs text-ink-mute">合计 {{ formatMinutes(d.week_minutes) }}</p>
        <EChart :option="trendOption" :height="170" class="mt-2" />
      </section>

      <!-- 科目分布 -->
      <section class="card mt-3 p-4 lg:mt-0 lg:order-8 lg:flex lg:flex-col">
        <div class="flex items-center justify-between gap-2">
          <h2 class="section-title">科目分布</h2>
          <div class="flex gap-1 rounded-xl bg-background p-0.5" role="tablist" aria-label="统计范围">
            <button
              v-for="n in [7, 30, 90]"
              :key="n"
              type="button"
              role="tab"
              :aria-selected="subjectDays === n"
              class="num rounded-lg px-2 py-1 text-[11px] font-black"
              :class="subjectDays === n ? 'bg-surface text-ink shadow-soft' : 'text-ink-mute'"
              @click="loadSubjects(n)"
            >
              {{ n }} 天
            </button>
          </div>
        </div>
        <p v-if="subjectItems.length" class="mt-0.5 text-xs text-ink-mute">合计 {{ formatMinutes(subjectTotal) }}</p>
        <p v-if="!subjectItems.length" class="mt-3 rounded-2xl bg-background px-3 py-6 text-center text-xs text-ink-mute lg:flex lg:flex-1 lg:items-center lg:justify-center">近 {{ subjectDays }} 天还没有专注记录</p>
        <div v-else class="mt-2 flex items-center gap-3 lg:flex-1">
          <EChart :option="subjectOption" :height="130" class="!w-[130px] shrink-0" />
          <ul class="min-w-0 flex-1 space-y-1.5">
            <li v-for="(s, i) in subjectItems" :key="s.subject" class="flex items-center gap-2 text-xs">
              <i class="h-2.5 w-2.5 shrink-0 rounded-full" :style="{ background: `rgb(var(--c-${PIE[i % PIE.length]}))` }" />
              <span class="min-w-0 flex-1 truncate font-semibold text-ink">{{ s.subject }}</span>
              <span class="num text-ink-mute" :class="s.percent !== undefined && 'hidden sm:inline lg:hidden xl:inline'">{{ formatMinutes(s.minutes) }}</span>
              <span v-if="s.percent !== undefined" class="num w-10 shrink-0 text-right font-bold text-ink-soft" :title="formatMinutes(s.minutes)">{{ Math.round(s.percent) }}%</span>
            </li>
          </ul>
        </div>
      </section>

      <!-- 排行榜 -->
      <section class="card mt-3 p-4 lg:mt-0 lg:order-9">
        <div class="mb-3 flex items-center justify-between gap-2">
          <h2 class="section-title">本周专注排行</h2>
          <div class="flex gap-1 rounded-xl bg-background p-0.5" role="tablist" aria-label="排行范围">
            <button type="button" role="tab" :aria-selected="boardScope === 'all'" class="rounded-lg px-2.5 py-1 text-[11px] font-black" :class="boardScope === 'all' ? 'bg-surface text-ink shadow-soft' : 'text-ink-mute'" @click="switchScope('all')">全站</button>
            <button type="button" role="tab" :aria-selected="boardScope === 'group'" class="rounded-lg px-2.5 py-1 text-[11px] font-black" :class="boardScope === 'group' ? 'bg-surface text-ink shadow-soft' : 'text-ink-mute'" @click="switchScope('group')">小组</button>
          </div>
        </div>
        <template v-if="boardScope === 'all'">
          <Leaderboard :board="d.leaderboard" />
          <button class="mt-2 w-full text-center text-xs font-bold text-primary" type="button" @click="openBoard">查看全部</button>
        </template>
        <template v-else>
          <div v-if="!stats.groupsLoaded" class="skeleton h-32" />
          <div v-else-if="!stats.groups.length" class="rounded-2xl bg-background px-3 py-5 text-center">
            <p class="text-xs text-ink-soft">和同学组个学习小组，只看组内排名</p>
            <RouterLink to="/groups" class="chip chip-active mt-3"><Icon icon="lucide:users" width="13" />创建或加入小组</RouterLink>
          </div>
          <template v-else>
            <div v-if="stats.groups.length > 1" class="scrollbar-hide -mx-1 mb-2 flex gap-1.5 overflow-x-auto px-1">
              <button v-for="g in stats.groups" :key="g.id" type="button" class="chip shrink-0 py-1" :class="g.id === activeGroup?.id && 'chip-active'" @click="loadGroupBoard(g.id)">{{ g.name }}</button>
            </div>
            <Leaderboard v-if="stats.groupBoard?.group_id === activeGroup?.id" :board="stats.groupBoard.leaderboard" />
            <div v-else class="skeleton h-32" />
            <RouterLink :to="{ name: 'groups', query: { id: activeGroup?.id } }" class="mt-2 block text-center text-xs font-bold text-primary">{{ activeGroup?.name }} · 管理小组</RouterLink>
          </template>
        </template>
      </section>

      <!-- 每周报告入口 -->
      <RouterLink to="/report" class="mt-3 flex items-center gap-3 rounded-3xl bg-surface px-4 py-3.5 shadow-soft lg:order-10 lg:mt-0 lg:col-span-2">
        <span class="flex h-10 w-10 items-center justify-center rounded-2xl bg-primary-light text-primary"><Icon icon="lucide:file-chart-column" width="20" /></span>
        <span class="flex-1">
          <span class="block text-sm font-black text-ink">每周学习报告</span>
          <span class="block text-[11px] text-ink-mute">专注、任务、科目与上周对比，附 AI 复盘</span>
        </span>
        <Icon icon="lucide:chevron-right" width="18" class="text-ink-mute" />
      </RouterLink>

      <!-- 成就 -->
      <section class="card mt-3 p-4 lg:mt-0 lg:order-11 lg:col-span-2">
        <div class="mb-3 flex items-center justify-between">
          <h2 class="section-title">成就</h2>
          <span class="num text-xs font-bold text-ink-mute">{{ unlocked }}/{{ d.achievements.length }}</span>
        </div>

        <!-- 下一个目标 -->
        <button v-if="d.next_goal" type="button" class="mb-4 flex w-full items-center gap-3 rounded-2xl bg-primary-light px-3.5 py-3 text-left" @click="badge = d.achievements.find((a) => a.code === d.next_goal.code)">
          <span class="flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl bg-surface text-primary"><Icon :icon="d.next_goal.icon" width="20" /></span>
          <span class="min-w-0 flex-1">
            <span class="block text-[10px] font-bold text-primary">下一个目标</span>
            <span class="block truncate text-sm font-black text-ink">{{ d.next_goal.text }}</span>
            <span class="mt-1.5 block h-1.5 overflow-hidden rounded-full bg-surface"><span class="block h-full rounded-full bg-primary" :style="{ width: `${d.next_goal.progress}%` }" /></span>
          </span>
        </button>

        <!-- 系列成就：每个系列一行，看得到每一阶 -->
        <h3 class="label">系列</h3>
        <ul class="grid gap-2 lg:grid-cols-2">
          <li v-for="s in seriesRows" :key="s.key" class="min-w-0">
            <button type="button" class="flex w-full min-w-0 items-center gap-3 rounded-2xl bg-background px-3 py-2.5 text-left" @click="badge = s.current">
              <span class="flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl" :class="s.done ? TIER_CLASS[s.done] : 'bg-surface text-ink-mute'"><Icon :icon="s.icon" width="20" /></span>
              <span class="min-w-0 flex-1">
                <span class="flex items-center gap-1.5">
                  <b class="text-sm font-black text-ink">{{ s.name }}</b>
                  <span class="flex gap-0.5" :aria-label="`已获得 ${s.done}/${s.tiers.length} 阶`">
                    <i v-for="t in s.tiers" :key="t.code" class="h-2 w-2 rounded-full" :class="t.unlocked ? TIER_CLASS[t.tier].split(' ')[0] : 'bg-ink-line'" :title="t.tier_name" />
                  </span>
                </span>
                <span v-if="s.next" class="block truncate text-[11px] text-ink-mute">下一阶「{{ s.next.tier_name }}」：{{ s.next.description }}</span>
                <span v-else class="block text-[11px] font-semibold text-success">全部获得</span>
                <span v-if="s.next" class="mt-1 flex items-center gap-2">
                  <span class="h-1 flex-1 overflow-hidden rounded-full bg-ink-line"><span class="block h-full bg-primary" :style="{ width: `${s.next.progress}%` }" /></span>
                  <span class="num shrink-0 text-[10px] text-ink-mute">{{ progressText(s.next) }}</span>
                </span>
              </span>
            </button>
          </li>
        </ul>

        <h3 class="label mt-4">纪念</h3>
        <div class="grid grid-cols-4 gap-3 lg:grid-cols-8">
          <button v-for="a in memorials" :key="a.code" class="flex flex-col items-center gap-1.5" type="button" @click="badge = a">
            <span class="relative flex h-14 w-14 items-center justify-center rounded-2xl" :class="a.unlocked ? 'bg-gold text-ink shadow-soft' : 'bg-background text-ink-mute'">
              <Icon :icon="a.icon" width="24" />
              <Icon v-if="!a.unlocked" icon="lucide:lock" width="12" class="absolute bottom-1 right-1" />
            </span>
            <span class="w-full truncate text-center text-[10px] font-bold" :class="a.unlocked ? 'text-ink' : 'text-ink-mute'">{{ a.title }}</span>
            <span v-if="!a.unlocked" class="h-1 w-10 overflow-hidden rounded-full bg-ink-line"><span class="block h-full bg-primary" :style="{ width: `${a.progress}%` }" /></span>
          </button>
        </div>

        <h3 class="label mt-4 flex items-center justify-between">隐藏<span class="num font-semibold text-ink-mute">已发现 {{ hiddenFound }}/{{ hiddenOnes.length }}</span></h3>
        <div class="grid grid-cols-4 gap-3 lg:grid-cols-9">
          <button v-for="a in hiddenOnes" :key="a.code" class="flex flex-col items-center gap-1.5" type="button" @click="badge = a">
            <span class="flex h-14 w-14 items-center justify-center rounded-2xl" :class="a.unlocked ? 'bg-xp-light text-xp shadow-soft' : 'border-2 border-dashed border-ink-line text-ink-mute'">
              <Icon :icon="a.icon" width="24" />
            </span>
            <span class="w-full truncate text-center text-[10px] font-bold" :class="a.unlocked ? 'text-ink' : 'text-ink-mute'">{{ a.unlocked ? a.title : '？？？' }}</span>
          </button>
        </div>
      </section>

      <!-- 等级贴纸：每升一级（Lv.2–59 里没有其他奖励的 49 级）得一张 -->
      <section v-if="d.stickers" class="card mt-3 p-4 lg:mt-0 lg:order-12 lg:col-span-2">
        <button type="button" class="flex w-full items-center justify-between text-left" @click="sheet = 'stickers'">
          <h2 class="section-title flex items-center gap-1.5"><Icon icon="lucide:sticker" width="16" class="text-primary" />贴纸册</h2>
          <span class="num flex items-center gap-1 text-xs font-bold text-ink-mute">{{ d.stickers.owned }}/{{ d.stickers.total }}<Icon icon="lucide:chevron-right" width="14" /></span>
        </button>
        <div v-if="recentStickers.length" class="mt-3 flex gap-2">
          <button v-for="s in recentStickers" :key="s.key" type="button" class="relative flex h-14 w-14 items-center justify-center rounded-2xl bg-background" :aria-label="s.name" @click="sheet = 'stickers'">
            <img :src="stickerSrc(s.key)" alt="" class="h-11 w-11" draggable="false" />
            <span v-if="stickerKeys.includes(s.key)" class="absolute -right-1 -top-1 flex h-4 w-4 items-center justify-center rounded-full bg-primary text-on-primary"><Icon icon="lucide:pin" width="9" /></span>
          </button>
        </div>
        <p class="mt-3 text-xs text-ink-soft">
          <template v-if="d.stickers.next">Lv.{{ d.stickers.next.level }} 得到「{{ d.stickers.next.name }}」</template>
          <template v-else>49 张贴纸已经集齐</template>
          <template v-if="d.stickers.owned"> · {{ stickerKeys.length ? `个人主页展示了 ${stickerKeys.length} 张` : '挑 3 张贴到个人主页' }}</template>
        </p>
      </section>
    </div>
   </div>

    <BottomSheet :open="sheet === 'stickers'" title="贴纸册" :subtitle="d?.stickers ? `已收集 ${d.stickers.owned}/${d.stickers.total} · 升级获得` : ''" @close="sheet = ''">
      <StickerBook v-if="d?.stickers" :book="d.stickers" :selected="stickerKeys" :busy="savingSticker" @toggle="toggleSticker" />
    </BottomSheet>

    <BottomSheet :open="sheet === 'levels'" title="等级奖励" subtitle="只有装饰和音效，不影响功能" @close="sheet = ''">
      <ul v-if="d?.level_unlocks" class="space-y-1.5">
        <li v-for="u in d.level_unlocks" :key="u.key" class="flex items-center gap-3 rounded-2xl px-3 py-2" :class="u.unlocked ? 'bg-primary-light' : 'bg-background'">
          <span class="num w-12 shrink-0 text-xs font-black" :class="u.unlocked ? 'text-primary' : 'text-ink-mute'">Lv.{{ u.level }}</span>
          <span v-if="u.kind === 'frame'" class="h-6 w-6 shrink-0 rounded-full bg-surface ring-2" :class="FRAME_RING[u.key]" />
          <Icon v-else :icon="KIND_ICON[u.kind]" width="18" class="shrink-0 text-ink-soft" />
          <span class="min-w-0 flex-1 truncate text-sm font-bold" :class="u.unlocked ? 'text-ink' : 'text-ink-mute'">{{ u.name }}</span>
          <Icon :icon="u.unlocked ? 'lucide:check' : 'lucide:lock'" width="14" :class="u.unlocked ? 'text-success' : 'text-ink-mute'" />
        </li>
      </ul>
      <p class="mt-3 text-[11px] leading-5 text-ink-mute">头像框自动戴上最高一级的；白噪音在专注页的声音里选，主题在「设置 → 主题」里选。其余等级每级得一张贴纸，在下方「贴纸册」里看。称号：Lv.5 学徒、10 自习常客、15 笔记达人、20 学术新星、25 学霸、30 学神、40 学海行者、50 博学之士、60 一代宗师，之后每 10 级加一颗星。</p>
    </BottomSheet>

    <BottomSheet :open="sheet === 'board'" title="本周专注排行" :subtitle="stats.leaderboard ? `${dayjs(stats.leaderboard.week_start).format('M/D')} 起 · 每周一重置` : ''" @close="sheet = ''">
      <Leaderboard v-if="stats.leaderboard" :board="stats.leaderboard" :limit="200" full @opt-out="toggleOptOut" />
      <div v-else class="skeleton h-40" />
    </BottomSheet>

    <BottomSheet :open="sheet === 'freezes'" title="断签保护卡" subtitle="连续学习每满 7 天获得 1 张，最多存 2 张" @close="sheet = ''">
      <div v-if="!stats.freezes" class="skeleton h-40" />
      <template v-else>
        <div class="flex items-center gap-4 rounded-3xl bg-primary-light p-4">
          <div class="flex gap-1.5">
            <Icon v-for="i in Math.max(stats.freezes.max, stats.freezes.held)" :key="i" icon="lucide:shield" width="30" :class="i <= stats.freezes.held ? 'text-primary' : 'text-ink-line'" />
          </div>
          <div class="text-xs text-ink-soft">
            <p class="text-sm font-black text-ink">持有 {{ stats.freezes.held }} 张</p>
            <p>{{ stats.freezes.held >= stats.freezes.max ? '已达上限' : `再连续学习 ${stats.freezes.next_freeze_in} 天获得下一张` }}</p>
          </div>
        </div>
        <p class="mt-3 text-[11px] leading-5 text-ink-mute">某天忘了学习时，会自动消耗保护卡补上那一天，连续天数不中断。缺的天数比持有的卡多时不会消耗（补不上也就不浪费）。断签后 2 天内做完"回归三步"，也能把连续记录接上，每月 1 次，不耗卡。保护卡和回归补上的日子不计入"坚持"成就。</p>
        <h3 class="label mt-4">使用记录</h3>
        <p v-if="!stats.freezes.history.length" class="rounded-2xl bg-background px-3 py-4 text-center text-xs text-ink-mute">还没有记录</p>
        <ul v-else class="space-y-1.5">
          <li v-for="h in stats.freezes.history" :key="h.day + h.kind" class="flex items-center gap-3 rounded-2xl bg-background px-3 py-2 text-xs">
            <Icon :icon="h.kind === 'used' ? 'lucide:shield-check' : h.kind === 'repaired' ? 'lucide:footprints' : 'lucide:plus-circle'" width="16" :class="h.kind === 'earned' ? 'text-success' : 'text-primary'" />
            <span class="flex-1 font-semibold text-ink">{{ h.label }}</span>
            <span class="num text-ink-mute">{{ dayjs(h.day).format('M月D日') }} {{ h.weekday }}</span>
          </li>
        </ul>
      </template>
    </BottomSheet>

    <BottomSheet :open="Boolean(badge)" @close="badge = null">
      <div v-if="badge" class="flex flex-col items-center pb-2 pt-4 text-center">
        <span class="flex h-20 w-20 items-center justify-center rounded-3xl" :class="[tierClass(badge), badge.unlocked && 'shadow-lift']">
          <Icon :icon="badge.icon" width="36" />
        </span>
        <p v-if="badge.series_name" class="mt-3 text-[11px] font-bold text-ink-mute">{{ badge.series_name }}系列 · 第 {{ badge.tier }} 阶</p>
        <p v-else-if="badge.kind === 'hidden'" class="mt-3 text-[11px] font-bold text-ink-mute">隐藏成就</p>
        <h3 class="mt-1 text-lg font-black text-ink">{{ badge.title }}</h3>
        <p class="mt-1 text-sm text-ink-soft">{{ badge.description }}</p>
        <p v-if="badge.rarity" class="mt-2 rounded-full bg-background px-2.5 py-0.5 text-[11px] font-semibold text-ink-mute">{{ badge.rarity.label }}</p>
        <template v-if="badge.unlocked">
          <p class="mt-3 text-xs font-semibold text-success">已于 {{ dayjs(badge.unlocked_at).format('YYYY年M月D日') }} 解锁 · +{{ badge.xp }} XP</p>
          <button class="chip mt-3" :class="showcaseCodes.includes(badge.code) && 'chip-active'" type="button" :disabled="savingShowcase" @click="toggleShowcase(badge)">
            <Icon :icon="showcaseCodes.includes(badge.code) ? 'lucide:check' : 'lucide:pin'" width="13" />{{ showcaseCodes.includes(badge.code) ? '已在个人主页展示' : '放到个人主页展示' }}
          </button>
        </template>
        <div v-else-if="badge.target" class="mt-4 w-full">
          <div class="h-2 overflow-hidden rounded-full bg-ink-line"><div class="h-full rounded-full bg-primary" :style="{ width: `${badge.progress}%` }" /></div>
          <p class="num mt-1.5 text-xs text-ink-mute">{{ progressText(badge) || `${badge.value} / ${badge.target}` }}{{ badge.series === 'focus' ? ' 小时' : '' }} · 解锁奖励 {{ badge.xp }} XP</p>
        </div>
        <p v-else class="mt-4 text-xs text-ink-mute">解锁奖励 {{ badge.xp }} XP</p>
      </div>
    </BottomSheet>
  </div>
</template>

<style scoped>
/* 三张指标卡：图标行固定 42px，数值和标签各占一行，三张卡片的字对齐在同一高度 */
.stat-card {
  @apply grid grid-rows-[42px_auto_auto] justify-items-center gap-1 p-3 text-center;
}
.stat-icon {
  @apply flex h-[42px] items-center justify-center;
}
.stat-value {
  @apply num flex h-7 items-baseline text-xl font-black leading-7 text-ink;
}
.stat-label {
  @apply flex h-5 items-center text-[10px] font-bold text-ink-mute;
}
</style>
