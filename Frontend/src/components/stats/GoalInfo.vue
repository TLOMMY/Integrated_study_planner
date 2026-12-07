<script setup>
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { Icon } from '@iconify/vue'
import { useRouter } from 'vue-router'

/**
 * 今日目标 ⓘ：和"连续天数"的打卡规则同样的小说明气泡——今天专注了多少、目标是多少、在哪里改。
 * goal 为后端 daily_goal_info：{ goal_minutes, done_minutes, progress, reached }
 */
const props = defineProps({ goal: { type: Object, default: null } })
const router = useRouter()

const text = computed(() => {
  const g = props.goal
  if (!g) return ''
  if (g.reached) return `今天已专注 ${g.done_minutes} 分钟，达成了 ${g.goal_minutes} 分钟的目标。`
  return `今天已专注 ${g.done_minutes} / ${g.goal_minutes} 分钟，还差 ${g.goal_minutes - g.done_minutes} 分钟。`
})

const open = ref(false)
const root = ref(null)
const bubble = ref(null)
const pos = ref({ top: 0, left: 0 })
const WIDTH = 240
const MARGIN = 12

const place = () => {
  const button = root.value?.querySelector('button')
  const frame = document.querySelector('.phone')
  if (!button || !frame) return
  const b = button.getBoundingClientRect()
  const f = frame.getBoundingClientRect()
  const height = bubble.value?.offsetHeight || 140
  const left = Math.max(MARGIN, Math.min(b.left + b.width / 2 - f.left - WIDTH / 2, f.width - WIDTH - MARGIN))
  let top = b.bottom - f.top + 6
  if (top + height > f.height - MARGIN) top = Math.max(MARGIN, b.top - f.top - 6 - height)
  pos.value = { top, left }
}
const onDoc = (event) => {
  if (root.value?.contains(event.target) || bubble.value?.contains(event.target)) return
  open.value = false
}
const close = () => (open.value = false)
const listen = (on) => {
  const method = on ? 'addEventListener' : 'removeEventListener'
  document[method]('click', onDoc, true)
  window[method]('scroll', close, true)
  window[method]('resize', close)
}
watch(open, async (value) => {
  listen(value)
  if (!value) return
  place()
  await nextTick()
  place()
})
onBeforeUnmount(() => listen(false))
const toSetting = () => {
  open.value = false
  router.push({ name: 'profile', query: { goal: 1 } })
}
</script>

<template>
  <span ref="root" class="relative inline-flex items-center">
    <button
      class="inline-flex h-5 w-5 items-center justify-center rounded-full text-ink-mute hover:bg-background hover:text-primary"
      type="button"
      :aria-expanded="open"
      aria-label="今日目标说明"
      title="今日目标说明"
      @click.stop.prevent="open = !open"
    >
      <Icon icon="lucide:info" width="14" />
    </button>
    <Teleport to="#overlay-root" defer>
      <span
        v-if="open"
        ref="bubble"
        role="tooltip"
        class="solid-pop absolute z-[95] block w-60 rounded-2xl border border-ink-line p-3 text-left text-xs font-normal leading-5 text-ink-soft shadow-lift"
        :style="{ top: `${pos.top}px`, left: `${pos.left}px` }"
        @click.stop
      >
        <span class="flex items-center gap-1.5 font-black text-ink"><Icon icon="lucide:target" width="14" class="text-success" />今日目标</span>
        <span class="mt-1 block">{{ text }}</span>
        <span class="mt-1 block text-ink-mute">按当天的专注分钟计算，达成后有额外 XP。目标在「我的 → 每日目标」修改。</span>
        <button type="button" class="mt-2 inline-flex items-center gap-1 rounded-full bg-primary-light px-2.5 py-1 font-bold text-primary" @click="toSetting">
          去修改目标<Icon icon="lucide:chevron-right" width="12" />
        </button>
      </span>
    </Teleport>
  </span>
</template>
