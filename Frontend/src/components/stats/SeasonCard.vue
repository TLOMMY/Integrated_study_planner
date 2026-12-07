<script setup>
/**
 * 月度挑战（只和上个月的自己比）+ 本学期限定成就。学期结束后没拿到的灰掉，拿到的留作纪念（past）。
 */
import { computed } from 'vue'
import { Icon } from '@iconify/vue'
import dayjs from 'dayjs'

const props = defineProps({
  monthly: { type: Object, default: null },
  term: { type: Object, default: null },
})
const hours = (m) => `${Math.round((m / 60) * 10) / 10} 小时`
const valueText = (item) => (item.unit === '分钟' ? `${Math.floor(item.value / 60)} / ${item.target / 60} 小时` : `${item.value} / ${item.target} ${item.unit}`)
const ended = computed(() => props.term?.items?.some((i) => i.ended))
</script>

<template>
  <section class="card p-4">
    <template v-if="monthly">
      <div class="flex items-center justify-between gap-3">
        <h2 class="section-title flex items-center gap-1.5"><Icon icon="lucide:calendar-range" width="16" class="text-primary" />{{ monthly.title }}</h2>
        <span class="num shrink-0 text-xs font-bold" :class="monthly.done ? 'text-success' : 'text-ink-mute'">{{ monthly.done ? `已完成 +${monthly.xp}` : `+${monthly.xp} XP` }}</span>
      </div>
      <div class="mt-2 h-2 overflow-hidden rounded-full bg-ink-line">
        <div class="h-full rounded-full transition-all" :class="monthly.done ? 'bg-success' : 'bg-primary'" :style="{ width: `${monthly.progress}%` }" />
      </div>
      <p class="mt-1.5 text-[11px] text-ink-mute">
        本月 {{ hours(monthly.minutes) }} · 上个月 {{ hours(monthly.last_month_minutes) }}，比上个月多一成就算完成
      </p>
    </template>

    <div v-if="term" class="mt-4 border-t border-ink-line pt-3">
      <div class="flex items-center justify-between gap-3">
        <h2 class="section-title flex items-center gap-1.5"><Icon icon="lucide:sparkle" width="16" class="text-gold" />学期限定</h2>
        <span v-if="term.term_end" class="text-[11px] text-ink-mute">{{ ended ? '本学期已结束' : `${dayjs(term.term_end).format('M月D日')} 截止` }}</span>
      </div>
      <p v-if="term.needs_setup" class="mt-2 text-xs text-ink-soft">在「课表 → 学期设置」填好开学日期后，这里会出现本学期的限定成就。</p>
      <ul v-else class="mt-2 grid grid-cols-2 gap-2">
        <li v-for="item in term.items" :key="item.code" class="min-w-0 rounded-2xl px-3 py-2.5" :class="item.unlocked ? 'bg-gold-light' : 'bg-background'" :style="item.ended && !item.unlocked ? 'opacity:.55' : ''">
          <p class="flex items-center gap-1.5 text-sm font-bold text-ink">
            <Icon :icon="item.icon" width="15" :class="item.unlocked ? 'text-gold' : 'text-ink-mute'" />
            <span class="truncate">{{ item.title }}</span>
          </p>
          <p class="mt-0.5 line-clamp-2 text-[11px] leading-4 text-ink-soft">{{ item.hint || item.description }}</p>
          <div class="mt-1.5 h-1.5 overflow-hidden rounded-full bg-ink-line">
            <div class="h-full rounded-full" :class="item.unlocked ? 'bg-gold' : 'bg-primary'" :style="{ width: `${item.progress}%` }" />
          </div>
          <p class="num mt-1 text-[10px] text-ink-mute">{{ item.unlocked ? '已获得' : item.ended ? '已结束' : valueText(item) }}</p>
        </li>
      </ul>
      <p v-if="term.past?.length" class="mt-2 text-[11px] text-ink-mute">
        往期纪念：<span v-for="p in term.past" :key="p.code" class="mr-2 inline-flex items-center gap-0.5"><Icon :icon="p.icon" width="11" />{{ p.title }}（{{ p.term.slice(0, 7) }}）</span>
      </p>
    </div>
  </section>
</template>
