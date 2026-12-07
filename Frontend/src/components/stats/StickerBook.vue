<script setup>
/**
 * 等级贴纸册：按 文具 / 校园 / 学科 / 节日 / 稀有 分组，已获得的彩色，没获得的灰色并标"Lv.X 解锁"。
 * 点已获得的贴纸：放到 / 移出个人主页展示（最多 3 张，组员和周榜里能看到）。
 */
import { computed } from 'vue'
import { Icon } from '@iconify/vue'
import { stickerSrc } from '@/utils/stickers'

const props = defineProps({
  book: { type: Object, required: true },
  selected: { type: Array, default: () => [] },
  busy: { type: Boolean, default: false },
})
const emit = defineEmits(['toggle'])
const picked = computed(() => new Set(props.selected))
</script>

<template>
  <div>
    <p class="rounded-2xl bg-background px-3 py-2 text-[11px] leading-5 text-ink-soft">
      点已获得的贴纸放到个人主页，最多 3 张，组员和周榜里能看到。已选 <b class="num text-ink">{{ selected.length }}</b>/3
    </p>
    <section v-for="g in book.groups" :key="g.key" class="mt-4">
      <h3 class="label flex items-center justify-between">
        {{ g.name }}<span class="num font-semibold text-ink-mute">Lv.{{ g.from }}–{{ g.to }} · {{ g.items.filter((s) => s.unlocked).length }}/{{ g.items.length }}</span>
      </h3>
      <ul class="grid grid-cols-4 gap-2 sm:grid-cols-5">
        <li v-for="s in g.items" :key="s.key">
          <button
            type="button"
            class="relative flex w-full flex-col items-center gap-1 rounded-2xl px-1 py-2 transition"
            :class="[s.unlocked ? 'bg-background hover:bg-primary-light/60' : 'bg-background/60', picked.has(s.key) && 'bg-primary-light ring-2 ring-primary']"
            :disabled="!s.unlocked || busy"
            :aria-pressed="picked.has(s.key)"
            :aria-label="s.unlocked ? `${s.name}${picked.has(s.key) ? '，已展示' : ''}` : `${s.name}，Lv.${s.level} 解锁`"
            @click="emit('toggle', s)"
          >
            <img :src="stickerSrc(s.key)" :alt="''" class="h-12 w-12" :class="!s.unlocked && 'sticker-locked'" loading="lazy" draggable="false" />
            <span class="w-full truncate text-center text-[10px] font-bold" :class="s.unlocked ? 'text-ink' : 'text-ink-mute'">
              {{ s.unlocked ? s.name : `Lv.${s.level}` }}
            </span>
            <span v-if="picked.has(s.key)" class="absolute right-1 top-1 flex h-4 w-4 items-center justify-center rounded-full bg-primary text-on-primary">
              <Icon icon="lucide:check" width="10" />
            </span>
            <Icon v-else-if="!s.unlocked" icon="lucide:lock" width="10" class="absolute right-1.5 top-1.5 text-ink-mute" />
          </button>
        </li>
      </ul>
    </section>
  </div>
</template>

<style scoped>
/* 没获得：灰色剪影（浅色、深色主题都看得出轮廓，但看不清配色） */
.sticker-locked {
  filter: grayscale(1) contrast(0.6);
  opacity: 0.28;
}
</style>
