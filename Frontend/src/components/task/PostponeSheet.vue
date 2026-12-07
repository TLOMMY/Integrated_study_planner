<script setup>
/**
 * 一键推迟：今天稍后 / 明天 / 选日期。后端在目标那天找不冲突的空闲段，排不下就顺到下一天，不超过最晚截止日。
 * 截止日前已经没有空位时，给出"拆小任务"和"让 AI 重新规划"两个办法。
 */
import { computed, ref, watch } from 'vue'
import dayjs from 'dayjs'
import { Icon } from '@iconify/vue'
import { useRouter } from 'vue-router'
import BottomSheet from '@/components/common/BottomSheet.vue'
import { useTasksStore } from '@/stores/tasks'
import { useUiStore } from '@/stores/ui'

const props = defineProps({
  open: { type: Boolean, default: false },
  task: { type: Object, default: null },
})
const emit = defineEmits(['close', 'done', 'edit'])
const tasks = useTasksStore()
const ui = useUiStore()
const router = useRouter()

const busy = ref('')
const picked = ref('')
const blocked = ref('')

const today = () => dayjs().format('YYYY-MM-DD')
const minDate = computed(() => dayjs().add(1, 'day').format('YYYY-MM-DD'))
const maxDate = computed(() => props.task?.deadline || undefined)
const tomorrowAllowed = computed(() => !props.task?.deadline || props.task.deadline >= minDate.value)
const deadlineText = computed(() => (props.task?.deadline ? dayjs(props.task.deadline).format('M月D日') : ''))

watch(
  () => props.open,
  (open) => {
    if (!open) return
    busy.value = ''
    blocked.value = ''
    picked.value = tomorrowAllowed.value ? minDate.value : today()
  },
)

const run = async (target, date) => {
  if (busy.value) return
  busy.value = target
  blocked.value = ''
  try {
    const revert = await tasks.postpone(props.task, target, date)
    emit('done', revert)
    emit('close')
  } catch (error) {
    // 409：那段时间都排不下了
    if (error?.status === 409) blocked.value = error.message
    else ui.fail(error)
  } finally {
    busy.value = ''
  }
}

const askAi = () => {
  const t = props.task
  const until = t.deadline ? `，${dayjs(t.deadline).format('M月D日')}前要完成` : ''
  emit('close')
  router.push({ name: 'ai', query: { q: `「${t.title}」大约要 ${t.duration_minutes} 分钟${until}，但最近都排不下。请帮我把它拆成几个小任务，分开排进空闲时间。` } })
}
</script>

<template>
  <BottomSheet :open="open" title="推迟到…" :subtitle="task ? task.title : ''" @close="emit('close')">
    <div v-if="task" class="space-y-2.5 pb-1">
      <button type="button" class="flex w-full items-center gap-3 rounded-2xl bg-background px-4 py-3 text-left transition hover:bg-primary-light/60" :disabled="Boolean(busy)" @click="run('later')">
        <Icon :icon="busy === 'later' ? 'lucide:loader-circle' : 'lucide:clock'" width="18" class="shrink-0 text-primary" :class="busy === 'later' && 'animate-spin'" />
        <span class="min-w-0 flex-1">
          <span class="block text-sm font-bold text-ink">今天稍后</span>
          <span class="block text-[11px] text-ink-mute">排进今天下一个空闲时段</span>
        </span>
      </button>
      <button v-if="tomorrowAllowed" type="button" class="flex w-full items-center gap-3 rounded-2xl bg-background px-4 py-3 text-left transition hover:bg-primary-light/60" :disabled="Boolean(busy)" @click="run('tomorrow')">
        <Icon :icon="busy === 'tomorrow' ? 'lucide:loader-circle' : 'lucide:sunrise'" width="18" class="shrink-0 text-primary" :class="busy === 'tomorrow' && 'animate-spin'" />
        <span class="min-w-0 flex-1">
          <span class="block text-sm font-bold text-ink">明天</span>
          <span class="block text-[11px] text-ink-mute">{{ task.start_time ? '原来的时间空着就用原来的，否则找一个空闲时段' : '只改日期' }}</span>
        </span>
      </button>
      <div v-if="tomorrowAllowed" class="flex items-center gap-2 rounded-2xl bg-background px-4 py-2.5">
        <Icon icon="lucide:calendar" width="18" class="shrink-0 text-primary" />
        <input v-model="picked" type="date" class="min-w-0 flex-1 bg-transparent text-sm font-bold text-ink outline-none" :min="minDate" :max="maxDate" aria-label="推迟到哪一天" />
        <button type="button" class="btn-primary shrink-0 rounded-full px-4 py-1.5 text-xs" :disabled="!picked || Boolean(busy)" @click="run('date', picked)">
          <Icon v-if="busy === 'date'" icon="lucide:loader-circle" width="14" class="animate-spin" />推迟
        </button>
      </div>
      <p v-if="deadlineText" class="px-1 text-[11px] text-ink-mute">最晚截止 {{ deadlineText }}，不会推迟到这之后</p>

      <div v-if="blocked" class="rounded-2xl bg-flame-light px-4 py-3" role="alert">
        <p class="text-xs font-semibold text-flame">{{ blocked }}</p>
        <div class="mt-2.5 flex flex-wrap gap-2">
          <button type="button" class="chip" @click="emit('edit', task)"><Icon icon="lucide:list-todo" width="13" />拆成子任务</button>
          <button type="button" class="chip chip-active" @click="askAi"><Icon icon="lucide:sparkles" width="13" />让 AI 帮忙</button>
        </div>
      </div>
    </div>
  </BottomSheet>
</template>
