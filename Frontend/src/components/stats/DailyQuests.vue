<script setup>
/**
 * 每日任务：三项小任务 + 宝箱。第三项每天可以换一次；三项都做完开宝箱（10–30 XP）。
 * quests 来自 /study/stats 的 quests 字段，操作后用接口返回的新数据通知父组件（update）。
 */
import { ref } from 'vue'
import { Icon } from '@iconify/vue'
import { studyApi } from '@/api'
import { useUiStore } from '@/stores/ui'

defineProps({ quests: { type: Object, required: true } })
const emit = defineEmits(['update'])
const ui = useUiStore()
const busy = ref('')

const swap = async () => {
  busy.value = 'swap'
  try {
    emit('update', await studyApi.swapQuest())
  } catch (error) {
    ui.fail(error)
  } finally {
    busy.value = ''
  }
}
const openChest = async () => {
  busy.value = 'chest'
  try {
    const result = await studyApi.openChest()
    emit('update', result)
    ui.reward(result.reward)
  } catch (error) {
    ui.fail(error)
  } finally {
    busy.value = ''
  }
}
</script>

<template>
  <section class="card p-4">
    <div class="flex items-center justify-between gap-3">
      <h2 class="section-title flex items-center gap-1.5"><Icon icon="lucide:list-todo" width="16" class="text-primary" />每日任务</h2>
      <span class="num text-xs font-bold text-ink-mute">{{ quests.items.filter((i) => i.done).length }}/3 · 零点刷新</span>
    </div>
    <ul class="mt-3 space-y-2">
      <li v-for="q in quests.items" :key="q.slot" class="flex min-w-0 items-center gap-3 rounded-2xl px-3 py-2.5" :class="q.done ? 'bg-success-light' : 'bg-background'">
        <span class="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl" :class="q.done ? 'bg-success text-on-success' : 'bg-surface text-ink-soft'">
          <Icon :icon="q.done ? 'lucide:check' : q.icon" width="16" />
        </span>
        <span class="min-w-0 flex-1">
          <span class="block truncate text-sm font-bold" :class="q.done ? 'text-success' : 'text-ink'">{{ q.title }}</span>
          <span class="mt-1 flex items-center gap-2">
            <span class="h-1.5 flex-1 overflow-hidden rounded-full bg-ink-line">
              <span class="block h-full rounded-full transition-all" :class="q.done ? 'bg-success' : 'bg-primary'" :style="{ width: `${Math.min(100, (q.value / q.target) * 100)}%` }" />
            </span>
            <span class="num shrink-0 text-[11px] text-ink-mute">{{ q.value }}/{{ q.target }}</span>
          </span>
        </span>
        <button
          v-if="q.rotating && quests.can_swap"
          type="button"
          class="flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-ink-mute hover:bg-surface"
          :disabled="Boolean(busy)"
          aria-label="换一项（每天一次）"
          title="换一项（每天一次）"
          @click="swap"
        >
          <Icon :icon="busy === 'swap' ? 'lucide:loader-circle' : 'lucide:refresh-cw'" width="15" :class="busy === 'swap' && 'animate-spin'" />
        </button>
        <span v-else class="num shrink-0 text-[11px] font-bold" :class="q.done ? 'text-success' : 'text-ink-mute'">+{{ q.xp }}</span>
      </li>
    </ul>
    <button
      type="button"
      class="mt-3 flex w-full items-center justify-center gap-2 rounded-2xl py-2.5 text-sm font-bold transition"
      :class="quests.chest.opened ? 'bg-gold-light text-ink' : quests.all_done ? 'bg-primary text-on-primary shadow-lift' : 'bg-background text-ink-mute'"
      :disabled="quests.chest.opened || !quests.all_done || Boolean(busy)"
      @click="openChest"
    >
      <Icon :icon="quests.chest.opened ? 'lucide:package-open' : 'lucide:package'" width="17" />
      <template v-if="quests.chest.opened">今天的宝箱：+{{ quests.chest.xp }} XP</template>
      <template v-else-if="quests.all_done">开宝箱</template>
      <template v-else>三项都完成后开宝箱（{{ quests.chest.min }}–{{ quests.chest.max }} XP）</template>
    </button>
  </section>
</template>
