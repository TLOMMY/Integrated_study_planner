<script setup>
/**
 * 周榜：按本周有效专注分钟排名。全站榜（带 board.self）顶部先显示"和上周的自己比"和两枚周徽章；
 * 退出周榜后只显示自己的数据。full 为 true 时（"查看全部"面板里）底部给出退出 / 回到周榜。
 */
import { Icon } from '@iconify/vue'
import UserAvatar from '@/components/common/UserAvatar.vue'
import { stickerSrc } from '@/utils/stickers'

defineProps({
  board: { type: Object, required: true },
  limit: { type: Number, default: 5 },
  full: { type: Boolean, default: false },
})
defineEmits(['opt-out'])
const MEDALS = ['bg-amber-400', 'bg-slate-400', 'bg-orange-400']
const FRAMES = {
  wood: 'ring-2 ring-[#A9825A]',
  bronze: 'ring-2 ring-[#B87333]',
  silver: 'ring-2 ring-[#A8B0B8]',
  gold: 'ring-2 ring-gold',
  prism: 'ring-2 ring-primary ring-offset-1 ring-offset-gold',
}
const hm = (m) => {
  const n = Math.max(0, Math.round(m || 0))
  if (n < 60) return `${n} 分钟`
  return n % 60 ? `${Math.floor(n / 60)} 小时 ${n % 60} 分` : `${n / 60} 小时`
}
const short = (m) => {
  const n = Math.max(0, Math.round(m || 0))
  return n < 60 ? `${n}m` : `${Math.floor(n / 60)}h${n % 60 ? `${n % 60}m` : ''}`
}
</script>

<template>
  <div>
    <!-- 和上周的自己比 + 周徽章 -->
    <div v-if="board.self" class="mb-2.5 rounded-2xl bg-background px-3 py-2.5">
      <p class="text-sm text-ink">
        本周专注 <b class="num">{{ hm(board.self.minutes) }}</b>
        <span v-if="board.self.diff !== 0" class="ml-1 text-xs" :class="board.self.diff > 0 ? 'text-success' : 'text-ink-soft'">
          比上周同期{{ board.self.diff > 0 ? '多' : '少' }} {{ hm(Math.abs(board.self.diff)) }}
        </span>
        <span v-else class="ml-1 text-xs text-ink-soft">和上周同期一样</span>
      </p>
      <div class="mt-2 flex flex-wrap gap-1.5">
        <span
          v-for="b in board.self.badges"
          :key="b.key"
          class="flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-bold"
          :class="b.earned ? 'bg-gold-light text-ink' : 'bg-ink-line/60 text-ink-mute'"
          :title="b.times ? `已经拿过 ${b.times} 次` : '还没拿过'"
        >
          <Icon :icon="b.earned ? 'lucide:badge-check' : 'lucide:badge'" width="12" :class="b.earned ? 'text-gold' : ''" />
          {{ b.label }}<template v-if="b.times"> · {{ b.times }} 次</template>
        </span>
      </div>
    </div>

    <p v-if="board.opted_out" class="rounded-2xl bg-background px-3 py-2 text-xs text-ink-soft">
      你已退出周榜：自己不上榜，也不看别人的排名。上面的专注时长和周徽章照常记录。
    </p>
    <template v-else>
      <ol class="space-y-1.5">
        <li
          v-for="entry in board.entries.slice(0, limit)"
          :key="entry.user_id"
          class="flex min-w-0 items-center gap-3 rounded-2xl px-3 py-2"
          :class="entry.is_me ? 'bg-primary-light ring-1 ring-primary/30' : 'bg-background'"
        >
          <span class="num flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-[11px] font-black" :class="entry.rank <= 3 ? [MEDALS[entry.rank - 1], 'text-white'] : 'text-ink-mute'">
            {{ entry.rank }}
          </span>
          <UserAvatar :user="entry" class="h-7 w-7 shrink-0 rounded-full text-xl" :class="FRAMES[entry.frame]" />
          <span class="min-w-0 flex-1 truncate text-sm font-bold" :class="entry.is_me ? 'text-primary' : 'text-ink'">
            {{ entry.is_me ? '我' : entry.name }}
            <span v-if="entry.level" class="num ml-1 text-[10px] font-semibold text-ink-mute">Lv.{{ entry.level }}</span>
            <span v-if="entry.is_demo" class="ml-1 rounded bg-ink-line px-1 text-[9px] font-semibold text-ink-mute">演示</span>
          </span>
          <!-- 在个人主页挑出来展示的等级贴纸 -->
          <span v-if="entry.stickers?.length" class="flex shrink-0 -space-x-1">
            <img v-for="s in entry.stickers" :key="s.key" :src="stickerSrc(s.key)" :alt="`展示的贴纸：${s.name}`" :title="s.name" class="h-6 w-6" loading="lazy" draggable="false" />
          </span>
          <!-- 组员在个人主页挑出来展示的成就 -->
          <span v-if="entry.badges?.length" class="flex shrink-0 gap-0.5">
            <span v-for="b in entry.badges" :key="b.code" class="flex h-5 w-5 items-center justify-center rounded-md bg-gold-light text-ink-soft" :title="b.title" :aria-label="`展示的成就：${b.title}`">
              <Icon :icon="b.icon" width="12" />
            </span>
          </span>
          <span class="num flex shrink-0 items-center gap-0.5 text-sm font-black text-primary"><Icon icon="lucide:hourglass" width="12" />{{ short(entry.minutes) }}</span>
        </li>
      </ol>
      <!-- 排名在展示范围之外时，单独补一行"我" -->
      <div v-if="board.me?.minutes && board.me.rank > limit" class="mt-1.5 flex items-center gap-3 rounded-2xl bg-primary-light px-3 py-2 ring-1 ring-primary/30">
        <span class="num flex h-6 w-6 shrink-0 items-center justify-center text-[11px] font-black text-ink-mute">{{ board.me.rank }}</span>
        <UserAvatar :user="board.me" class="h-7 w-7 shrink-0 rounded-full text-xl" :class="FRAMES[board.me.frame]" />
        <span class="min-w-0 flex-1 truncate text-sm font-bold text-primary">我</span>
        <span class="num flex items-center gap-0.5 text-sm font-black text-primary"><Icon icon="lucide:hourglass" width="12" />{{ short(board.me.minutes) }}</span>
      </div>
      <p v-if="!board.me?.minutes" class="mt-2 rounded-2xl bg-background px-3 py-2 text-xs text-ink-soft">
        本周还没有专注记录，专注满 5 分钟就能上榜
      </p>
      <p v-if="board.total_minutes" class="mt-2 text-xs text-ink-soft">小组本周共专注 {{ hm(board.total_minutes) }}</p>
    </template>

    <div v-if="full && board.self" class="mt-3 flex items-center justify-between gap-3 border-t border-ink-line pt-3 text-xs text-ink-soft">
      <span>按有效专注排名：单次满 5 分钟、每天最多计 8 小时，离线补交的不计入</span>
      <button type="button" class="shrink-0 rounded-full px-3 py-1 font-bold text-primary ring-1 ring-primary/30" @click="$emit('opt-out', !board.opted_out)">
        {{ board.opted_out ? '回到周榜' : '退出周榜' }}
      </button>
    </div>
  </div>
</template>
