<script setup>
/**
 * 计划健康度的处理面板："需要调整"时每天最多自动弹出一次，也可以从日程页的提示条打开。
 * 办法：让 AI 重新规划 / 自动分散（预览后确认，可撤销）/ 减负（移到收集箱或删除）/ 去学习计划页 / 先从小事开始。
 * 文字只描述情况、给出办法，不批评用户。
 */
import { computed, ref, watch } from 'vue'
import dayjs from 'dayjs'
import { Icon } from '@iconify/vue'
import { useRouter } from 'vue-router'
import BottomSheet from '@/components/common/BottomSheet.vue'
import { dayApi, studyApi, taskApi } from '@/api'
import { useTasksStore } from '@/stores/tasks'
import { useUiStore } from '@/stores/ui'
import { compactMinutes, weekdayLabel } from '@/utils/dates'

const props = defineProps({
  open: { type: Boolean, default: false },
  health: { type: Object, default: null },
  // 直接打开某一步（回归第三步"看本周安排"里的"自动分散"）
  start: { type: String, default: 'menu' },
})
// later：点了"以后再说"；acted：用了某个办法；changed：改了任务，带撤销函数
const emit = defineEmits(['close', 'later', 'acted', 'changed'])
const router = useRouter()
const tasks = useTasksStore()
const ui = useUiStore()

const step = ref('menu') // menu / spread / lighten
const busy = ref('')
const spread = ref(null)
const lighten = ref(null)
const chosen = ref(new Set())

watch(
  () => props.open,
  (open) => {
    if (!open) return
    step.value = 'menu'
    busy.value = ''
    spread.value = null
    lighten.value = null
    if (props.start === 'spread') openSpread()
  },
)

const title = computed(() => ({ spread: '自动分散', lighten: '减负' })[step.value] || (props.health?.level === 'adjust' ? '计划需要调整一下' : '最近推迟有点多'))
const subtitle = computed(() => {
  if (step.value === 'spread') return spread.value ? `每天不超过 ${spread.value.cap_minutes} 分钟，按截止日和优先级排开` : ''
  if (step.value === 'lighten') return '低优先级、很久没动的任务，可以先放一放'
  return '选一个办法，都可以撤销或随时改'
})

// ---------------------------------------------------------------- 让 AI 重新规划
const askAi = async () => {
  busy.value = 'ai'
  try {
    const { prompt } = await dayApi.healthPrompt()
    emit('acted')
    emit('close')
    router.push({ name: 'ai', query: { q: prompt } })
  } catch (error) {
    ui.fail(error)
  } finally {
    busy.value = ''
  }
}

// ---------------------------------------------------------------- 自动分散
const openSpread = async () => {
  step.value = 'spread'
  try {
    spread.value = await taskApi.spreadPreview()
  } catch (error) {
    step.value = 'menu'
    ui.fail(error)
  }
}
const spreadDays = computed(() => {
  const groups = {}
  for (const item of spread.value?.items || []) (groups[item.date] ||= []).push(item)
  return Object.entries(groups).map(([date, items]) => ({ date, items, minutes: items.reduce((s, i) => s + i.minutes, 0) }))
})
const commitSpread = async () => {
  const items = spread.value.items.map((i) => ({ id: i.task_id, due_date: i.date, start_time: i.start_time }))
  busy.value = 'spread'
  try {
    const result = await taskApi.schedule(items, 'spread')
    await tasks.afterChange()
    emit('acted')
    emit('changed', {
      message: `已把 ${items.length} 个任务分散到 ${spreadDays.value.length} 天`,
      revert: async () => {
        await taskApi.schedule(result.before, 'undo')
        await tasks.afterChange()
      },
    })
    emit('close')
  } catch (error) {
    ui.fail(error)
  } finally {
    busy.value = ''
  }
}

// ---------------------------------------------------------------- 减负
const openLighten = async () => {
  step.value = 'lighten'
  try {
    lighten.value = await taskApi.lighten()
    chosen.value = new Set(lighten.value.items.map((t) => t.id))
  } catch (error) {
    step.value = 'menu'
    ui.fail(error)
  }
}
const toggleChosen = (id) => {
  const next = new Set(chosen.value)
  next.has(id) ? next.delete(id) : next.add(id)
  chosen.value = next
}
const toInbox = async () => {
  const ids = [...chosen.value]
  if (!ids.length) return
  busy.value = 'inbox'
  try {
    const result = await taskApi.schedule(ids.map((id) => ({ id, due_date: null, start_time: null })), 'inbox')
    await tasks.afterChange()
    emit('acted')
    emit('changed', {
      message: `已把 ${ids.length} 个任务移到收集箱`,
      revert: async () => {
        await taskApi.schedule(result.before, 'undo')
        await tasks.afterChange()
      },
    })
    emit('close')
  } catch (error) {
    ui.fail(error)
  } finally {
    busy.value = ''
  }
}
const removeChosen = async () => {
  const ids = [...chosen.value]
  if (!ids.length) return
  const ok = await ui.confirm({ title: '删除任务', message: `删除这 ${ids.length} 个任务？删除后不能恢复。`, confirmText: '删除', danger: true })
  if (!ok) return
  busy.value = 'delete'
  try {
    await tasks.batch({ ids, action: 'delete' }, `已删除 ${ids.length} 个任务`)
    emit('acted')
    emit('close')
  } catch (error) {
    ui.fail(error)
  } finally {
    busy.value = ''
  }
}

// ---------------------------------------------------------------- 其余
const toPlans = () => {
  emit('acted')
  emit('close')
  router.push({ name: 'plans' })
}
const smallSteps = async () => {
  busy.value = 'recovery'
  try {
    await studyApi.startRecovery()
    emit('acted')
    emit('close')
    router.push({ name: 'statistics' })
  } catch (error) {
    ui.fail(error)
  } finally {
    busy.value = ''
  }
}
const later = () => {
  emit('later')
  emit('close')
}
</script>

<template>
  <BottomSheet :open="open" :title="title" :subtitle="subtitle" @close="step === 'menu' ? later() : (step = 'menu')">
    <!-- 选办法 -->
    <div v-if="step === 'menu' && health" class="space-y-2.5 pb-1">
      <ul v-if="health.reasons?.length" class="space-y-1 rounded-2xl bg-gold-light/60 px-4 py-3">
        <li v-for="r in health.reasons" :key="r.code" class="flex items-start gap-2 text-xs leading-5 text-ink-soft">
          <Icon icon="lucide:info" width="13" class="mt-1 shrink-0 text-ink-mute" />{{ r.text }}
        </li>
      </ul>
      <button type="button" class="option" :disabled="Boolean(busy)" @click="askAi">
        <Icon :icon="busy === 'ai' ? 'lucide:loader-circle' : 'lucide:sparkles'" width="18" class="shrink-0 text-primary" :class="busy === 'ai' && 'animate-spin'" />
        <span class="min-w-0 flex-1"><b>让 AI 重新规划</b><small>带上逾期、多次推迟的任务和未来 7 天的空闲时间，先出安排，确认后才写入</small></span>
      </button>
      <button type="button" class="option" :disabled="Boolean(busy)" @click="openSpread">
        <Icon icon="lucide:calendar-range" width="18" class="shrink-0 text-primary" />
        <span class="min-w-0 flex-1"><b>自动分散</b><small>按截止日和优先级，平均排进截止日前的空闲时段，可以撤销</small></span>
      </button>
      <button type="button" class="option" :disabled="Boolean(busy)" @click="openLighten">
        <Icon icon="lucide:feather" width="18" class="shrink-0 text-primary" />
        <span class="min-w-0 flex-1"><b>减负</b><small>低优先级、很久没动的任务，先移到收集箱</small></span>
      </button>
      <button type="button" class="option" :disabled="Boolean(busy)" @click="toPlans">
        <Icon icon="lucide:map" width="18" class="shrink-0 text-primary" />
        <span class="min-w-0 flex-1"><b>去学习计划页调整</b><small>改计划的时间范围，或者归档暂时不做的计划</small></span>
      </button>
      <button type="button" class="option" :disabled="Boolean(busy)" @click="smallSteps">
        <Icon :icon="busy === 'recovery' ? 'lucide:loader-circle' : 'lucide:footprints'" width="18" class="shrink-0 text-primary" :class="busy === 'recovery' && 'animate-spin'" />
        <span class="min-w-0 flex-1"><b>先从小事开始</b><small>专注 10 分钟、完成 1 个小任务、看一眼本周安排</small></span>
      </button>
      <button type="button" class="w-full py-2 text-center text-xs font-bold text-ink-mute" @click="later">以后再说</button>
    </div>

    <!-- 自动分散预览 -->
    <div v-else-if="step === 'spread'" class="space-y-3 pb-1">
      <div v-if="!spread" class="skeleton h-40" />
      <template v-else>
        <p v-if="!spread.items.length" class="rounded-2xl bg-background px-3 py-6 text-center text-xs text-ink-mute">截止日前已经排不下了，试试"让 AI 重新规划"或"减负"</p>
        <section v-for="d in spreadDays" :key="d.date">
          <h3 class="label flex items-center justify-between">
            <span>{{ dayjs(d.date).format('M月D日') }} {{ weekdayLabel(d.date) }}</span>
            <span class="num font-semibold text-ink-mute">{{ compactMinutes(d.minutes) }}</span>
          </h3>
          <ul class="space-y-1.5">
            <li v-for="i in d.items" :key="i.task_id" class="flex items-center gap-3 rounded-2xl bg-background px-3 py-2 text-xs">
              <span class="num w-11 shrink-0 font-bold text-primary">{{ i.start_time }}</span>
              <span class="min-w-0 flex-1 truncate font-semibold text-ink">{{ i.title }}</span>
              <span class="num shrink-0 text-ink-mute">{{ i.minutes }} 分钟</span>
            </li>
          </ul>
        </section>
        <p v-if="spread.unplaced.length" class="text-[11px] text-ink-mute">另有 {{ spread.unplaced.length }} 个排不下：{{ spread.unplaced.map((u) => u.title).slice(0, 3).join('、') }}{{ spread.unplaced.length > 3 ? '…' : '' }}</p>
      </template>
    </div>

    <!-- 减负 -->
    <div v-else-if="step === 'lighten'" class="space-y-2 pb-1">
      <div v-if="!lighten" class="skeleton h-40" />
      <p v-else-if="!lighten.items.length" class="rounded-2xl bg-background px-3 py-6 text-center text-xs text-ink-mute">没有找到可以先放一放的任务</p>
      <template v-else>
        <button
          v-for="t in lighten.items"
          :key="t.id"
          type="button"
          role="checkbox"
          :aria-checked="chosen.has(t.id)"
          class="flex w-full items-center gap-3 rounded-2xl bg-background px-3 py-2.5 text-left"
          @click="toggleChosen(t.id)"
        >
          <span class="flex h-[18px] w-[18px] shrink-0 items-center justify-center rounded-md border-2" :class="chosen.has(t.id) ? 'border-primary bg-primary text-on-primary' : 'border-ink-line'">
            <Icon v-if="chosen.has(t.id)" icon="lucide:check" width="12" />
          </span>
          <span class="min-w-0 flex-1">
            <span class="block truncate text-sm font-semibold text-ink">{{ t.title }}</span>
            <span class="block text-[11px] text-ink-mute">{{ t.reason }}</span>
          </span>
        </button>
      </template>
    </div>

    <template v-if="step !== 'menu'" #footer>
      <div v-if="step === 'spread'" class="grid grid-cols-[1fr_2fr] gap-2.5">
        <button class="btn-ghost rounded-full" type="button" @click="step = 'menu'">返回</button>
        <button class="btn-primary rounded-full" type="button" :disabled="!spread?.items.length || Boolean(busy)" @click="commitSpread">
          <Icon v-if="busy === 'spread'" icon="lucide:loader-circle" width="16" class="animate-spin" />按这样排
        </button>
      </div>
      <div v-else class="grid grid-cols-[auto_1fr_1fr] gap-2.5">
        <button class="btn-ghost rounded-full px-4" type="button" @click="step = 'menu'">返回</button>
        <button class="btn-ghost rounded-full" type="button" :disabled="!chosen.size || Boolean(busy)" @click="removeChosen">删除</button>
        <button class="btn-primary rounded-full" type="button" :disabled="!chosen.size || Boolean(busy)" @click="toInbox">
          <Icon v-if="busy === 'inbox'" icon="lucide:loader-circle" width="16" class="animate-spin" />移到收集箱
        </button>
      </div>
    </template>
  </BottomSheet>
</template>

<style scoped>
.option {
  @apply flex w-full items-center gap-3 rounded-2xl bg-background px-4 py-3 text-left transition hover:bg-primary-light/60 disabled:opacity-60;
}
.option b {
  @apply block text-sm font-bold text-ink;
}
.option small {
  @apply mt-0.5 block text-[11px] leading-4 text-ink-mute;
}
</style>
