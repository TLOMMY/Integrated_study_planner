<script setup>
/**
 * 头像裁剪：拖动调整位置，滚轮 / 双指 / 滑块缩放，圆形取景框里的区域导出成 512px JPEG 再上传。
 * 不引第三方库。服务器仍会居中裁正方形并缩到 256px；这里导出的已是正方形，取景不会再变。
 */
import { computed, onBeforeUnmount, reactive, ref, watch } from 'vue'
import { Icon } from '@iconify/vue'
import BottomSheet from '@/components/common/BottomSheet.vue'

const props = defineProps({
  file: { type: Object, default: null },
  busy: { type: Boolean, default: false },
})
const emit = defineEmits(['confirm', 'close', 'error'])

const STAGE = 272
const OUT = 512
const MAX_ZOOM = 4
const stage = ref(null)
const url = ref('')
const natural = reactive({ w: 0, h: 0 })
const view = reactive({ zoom: 1, x: 0, y: 0 })
let image = null

// zoom = 1 时图片短边正好盖满取景框
const scale = computed(() => (natural.w ? (STAGE / Math.min(natural.w, natural.h)) * view.zoom : 1))
const imgStyle = computed(() => ({
  width: `${natural.w * scale.value}px`,
  height: `${natural.h * scale.value}px`,
  transform: `translate3d(${view.x}px, ${view.y}px, 0)`,
}))

// 图片始终盖满取景框，不露出空白
const clamp = () => {
  view.x = Math.min(0, Math.max(STAGE - natural.w * scale.value, view.x))
  view.y = Math.min(0, Math.max(STAGE - natural.h * scale.value, view.y))
}
// 以 (cx, cy)（取景框内坐标）为中心缩放
const setZoom = (zoom, cx = STAGE / 2, cy = STAGE / 2) => {
  const next = Math.min(MAX_ZOOM, Math.max(1, zoom))
  const ratio = next / view.zoom
  view.x = cx - (cx - view.x) * ratio
  view.y = cy - (cy - view.y) * ratio
  view.zoom = next
  clamp()
}

const release = () => {
  if (url.value) URL.revokeObjectURL(url.value)
  url.value = ''
}
watch(
  () => props.file,
  (file) => {
    release()
    image = null
    natural.w = natural.h = 0
    if (!file) return
    const src = URL.createObjectURL(file)
    const img = new Image()
    img.onload = () => {
      if (props.file !== file) return
      image = img
      natural.w = img.naturalWidth
      natural.h = img.naturalHeight
      view.zoom = 1
      view.x = (STAGE - natural.w * scale.value) / 2
      view.y = (STAGE - natural.h * scale.value) / 2
    }
    img.onerror = () => props.file === file && emit('error')
    img.src = src
    url.value = src
  },
  { immediate: true },
)
onBeforeUnmount(release)

// ---------------------------------------------------------------- 拖动 / 双指缩放
const pointers = new Map()
let last = null
const snapshot = () => {
  const pts = [...pointers.values()]
  const cx = pts.reduce((sum, p) => sum + p.x, 0) / pts.length
  const cy = pts.reduce((sum, p) => sum + p.y, 0) / pts.length
  const dist = pts.length > 1 ? Math.hypot(pts[0].x - pts[1].x, pts[0].y - pts[1].y) : 0
  return { cx, cy, dist }
}
const onDown = (event) => {
  if (!natural.w) return
  event.currentTarget.setPointerCapture?.(event.pointerId)
  pointers.set(event.pointerId, { x: event.clientX, y: event.clientY })
  last = snapshot()
}
const onMove = (event) => {
  if (!pointers.has(event.pointerId) || !last) return
  pointers.set(event.pointerId, { x: event.clientX, y: event.clientY })
  const now = snapshot()
  view.x += now.cx - last.cx
  view.y += now.cy - last.cy
  if (now.dist && last.dist) {
    const rect = stage.value.getBoundingClientRect()
    setZoom((view.zoom * now.dist) / last.dist, now.cx - rect.left, now.cy - rect.top)
  } else {
    clamp()
  }
  last = now
}
const onUp = (event) => {
  pointers.delete(event.pointerId)
  last = pointers.size ? snapshot() : null
}
const onWheel = (event) => {
  if (!natural.w) return
  const rect = stage.value.getBoundingClientRect()
  setZoom(view.zoom * (event.deltaY < 0 ? 1.1 : 1 / 1.1), event.clientX - rect.left, event.clientY - rect.top)
}

// ---------------------------------------------------------------- 导出
const confirm = () => {
  if (!image || props.busy) return
  const canvas = document.createElement('canvas')
  canvas.width = canvas.height = OUT
  const ctx = canvas.getContext('2d')
  // 透明 png 垫上和服务器一致的米白底
  ctx.fillStyle = '#fbf9f4'
  ctx.fillRect(0, 0, OUT, OUT)
  ctx.imageSmoothingQuality = 'high'
  const s = scale.value
  ctx.drawImage(image, -view.x / s, -view.y / s, STAGE / s, STAGE / s, 0, 0, OUT, OUT)
  canvas.toBlob((blob) => blob && emit('confirm', new File([blob], 'avatar.jpg', { type: 'image/jpeg' })), 'image/jpeg', 0.92)
}
</script>

<template>
  <BottomSheet :open="!!file" title="裁剪头像" subtitle="拖动调整位置，双指、滚轮或滑块缩放" @close="emit('close')">
    <div class="flex flex-col items-center gap-4 pb-2">
      <div
        ref="stage"
        class="relative cursor-grab touch-none select-none overflow-hidden rounded-3xl bg-black/80 active:cursor-grabbing"
        :style="{ width: `${STAGE}px`, height: `${STAGE}px` }"
        @pointerdown="onDown"
        @pointermove="onMove"
        @pointerup="onUp"
        @pointercancel="onUp"
        @wheel.prevent="onWheel"
      >
        <img v-if="natural.w" :src="url" alt="" draggable="false" class="pointer-events-none absolute left-0 top-0 max-w-none" :style="imgStyle" />
        <div v-else class="absolute inset-0 flex items-center justify-center text-white/70"><Icon icon="lucide:loader-circle" width="24" class="animate-spin" /></div>
        <!-- 圆形取景框：框外压暗 -->
        <div class="pointer-events-none absolute inset-0 rounded-full ring-2 ring-white/80" style="box-shadow: 0 0 0 9999px rgb(0 0 0 / 0.45)" />
      </div>
      <label class="flex w-full items-center gap-3" :style="{ maxWidth: `${STAGE}px` }">
        <Icon icon="lucide:zoom-out" width="16" class="shrink-0 text-ink-mute" />
        <input
          type="range"
          min="1"
          :max="MAX_ZOOM"
          step="0.01"
          :value="view.zoom"
          class="h-1.5 flex-1 accent-primary"
          aria-label="缩放头像"
          :disabled="!natural.w"
          @input="setZoom(Number($event.target.value))"
        />
        <Icon icon="lucide:zoom-in" width="16" class="shrink-0 text-ink-mute" />
      </label>
    </div>
    <template #footer>
      <div class="grid grid-cols-2 gap-3">
        <button class="btn bg-background text-ink" type="button" :disabled="busy" @click="emit('close')">取消</button>
        <button class="btn-primary" type="button" :disabled="busy || !natural.w" @click="confirm">
          <Icon v-if="busy" icon="lucide:loader-circle" width="16" class="animate-spin" />{{ busy ? '上传中…' : '使用这张' }}
        </button>
      </div>
    </template>
  </BottomSheet>
</template>
