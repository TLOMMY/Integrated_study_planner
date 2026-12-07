<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Icon } from '@iconify/vue'
import BottomSheet from '@/components/common/BottomSheet.vue'
import UserAvatar from '@/components/common/UserAvatar.vue'
import AvatarCropper from '@/components/common/AvatarCropper.vue'
import { useAuthStore } from '@/stores/auth'
import { useGameStore } from '@/stores/game'
import { useHomeStore } from '@/stores/home'
import { useStatsStore } from '@/stores/plans'
import { useUiStore } from '@/stores/ui'
import { reminderEnabled, setReminderEnabled } from '@/composables/useClassReminder'
import { stickerSrc } from '@/utils/stickers'

const router = useRouter()
const route = useRoute()
const auth = useAuthStore()
const game = useGameStore()
const ui = useUiStore()
const stats = useStatsStore()
const showcase = computed(() => stats.data?.showcase || [])
const stickerShowcase = computed(() => stats.data?.sticker_showcase || [])

const AVATARS = ['🦉', '🐼', '🦊', '🐱', '🐯', '🐧', '🐨', '🐸', '🦄', '🐳', '🐝', '🌱']
const GOALS = [15, 30, 60, 90, 120, 180]

const sheet = ref('')
onMounted(() => {
  if (!stats.data) stats.load().catch(() => {})
  // 成长页"今日目标"的说明里点"去修改目标"：直接打开每日目标
  if (route.query.goal) {
    sheet.value = 'goal'
    router.replace({ query: {} })
  }
})
const name = ref('')
const pwd = reactive({ old_password: '', new_password: '' })
const saving = ref(false)

watch(sheet, (value) => {
  if (value === 'name') name.value = auth.user?.full_name || ''
  if (value === 'password') Object.assign(pwd, { old_password: '', new_password: '' })
})

const save = async (payload, message = '已保存') => {
  saving.value = true
  try {
    await auth.updateProfile(payload)
    useHomeStore().refresh()
    ui.success(message)
    sheet.value = ''
  } catch (error) {
    ui.fail(error)
  } finally {
    saving.value = false
  }
}

// ---------------------------------------------------------------- 自定义头像（上传图片）
const avatarInput = ref(null)
const uploading = ref(false)
// 原图只在本机裁剪，真正上传的是裁好的 512px 图片，所以原图放宽到 20MB
const AVATAR_MAX = 20 * 1024 * 1024
const cropFile = ref(null)
const pickAvatar = () => {
  if (auth.isDemo) return ui.toast('演示账号不能上传头像，注册自己的账号后再试', 'info')
  avatarInput.value?.click()
}
const onAvatarFile = (event) => {
  const file = event.target.files?.[0]
  event.target.value = ''
  if (!file) return
  if (!/^image\/(png|jpeg|webp)$/.test(file.type)) return ui.toast('头像只支持 png / jpg / webp 图片', 'warning')
  if (file.size > AVATAR_MAX) return ui.toast('图片不能超过 20MB', 'warning')
  sheet.value = ''
  cropFile.value = file
}
const uploadCropped = async (file) => {
  uploading.value = true
  try {
    await auth.uploadAvatar(file)
    ui.success('头像已更新')
    cropFile.value = null
  } catch (error) {
    ui.fail(error)
  } finally {
    uploading.value = false
  }
}
const onCropError = () => {
  cropFile.value = null
  ui.toast('这张图片读不出来，换一张试试', 'warning')
}

// 点头像看大图，点笔才是更换
const viewer = ref(false)
const onViewerKey = (event) => event.key === 'Escape' && (viewer.value = false)
watch(viewer, (open) => (open ? window.addEventListener('keydown', onViewerKey) : window.removeEventListener('keydown', onViewerKey)))
onBeforeUnmount(() => window.removeEventListener('keydown', onViewerKey))
const useEmoji = async (emoji) => {
  saving.value = true
  try {
    // 选 emoji 时同时去掉自定义图片，否则图片会继续盖住 emoji
    if (auth.user?.avatar_url) await auth.deleteAvatar()
    if (emoji && emoji !== auth.user?.avatar) await auth.updateProfile({ avatar: emoji })
    useHomeStore().refresh()
    ui.success('头像已更新')
    sheet.value = ''
  } catch (error) {
    ui.fail(error)
  } finally {
    saving.value = false
  }
}

const changePassword = async () => {
  if (pwd.new_password.length < 6) return ui.toast('新密码至少 6 位', 'warning')
  saving.value = true
  try {
    await auth.changePassword({ ...pwd })
    ui.success('密码已修改，其他设备需要重新登录')
    sheet.value = ''
  } catch (error) {
    ui.fail(error)
  } finally {
    saving.value = false
  }
}

const toggleReminder = () => {
  setReminderEnabled(!reminderEnabled.value)
  ui.toast(reminderEnabled.value ? '已开启课前 10 分钟提醒' : '已关闭课前提醒', 'info')
}

const logout = async () => {
  if (!(await ui.confirm({ title: '退出登录', message: '本机保存的 AI 对话记录会保留。', confirmText: '退出' }))) return
  auth.logout()
  router.replace('/login')
}
</script>

<template>
  <div class="scrollbar-hide h-full overflow-y-auto pb-24 lg:pb-10">
    <section class="bg-primary-light/60 px-5 pb-6 pt-[calc(var(--safe-top)+16px)]">
      <button class="icon-btn lg:invisible" type="button" aria-label="返回" @click="router.back()"><Icon icon="lucide:chevron-left" width="20" /></button>
      <div class="mt-2 flex flex-col items-center text-center">
        <div class="relative h-24 w-24">
          <button class="flex h-full w-full items-center justify-center rounded-full bg-surface text-5xl shadow-soft" type="button" aria-label="查看头像大图" @click="viewer = true">
            <UserAvatar :user="auth.user" class="h-full w-full rounded-full" />
          </button>
          <button class="absolute -bottom-0.5 -right-0.5 flex h-8 w-8 items-center justify-center rounded-full bg-primary text-on-primary ring-4 ring-primary-light" type="button" aria-label="更换头像" @click="sheet = 'avatar'">
            <Icon icon="lucide:pencil" width="14" />
          </button>
        </div>
        <button class="mt-3 flex items-center gap-1 text-xl font-black text-ink" type="button" @click="sheet = 'name'">
          {{ auth.displayName }}<Icon icon="lucide:pencil" width="14" class="text-ink-mute" />
        </button>
        <p class="mt-0.5 text-xs text-ink-mute">{{ auth.user?.email }}<span v-if="auth.isDemo" class="ml-1 rounded bg-flame-light px-1.5 text-flame">演示账号</span></p>
        <div v-if="game.level" class="mt-3 flex gap-2">
          <span class="rounded-full bg-xp-light px-3 py-1 text-xs font-black text-xp">Lv.{{ game.level.level }}</span>
          <span class="rounded-full bg-flame-light px-3 py-1 text-xs font-black text-flame">🔥 {{ game.streak?.current ?? 0 }} 天</span>
        </div>
        <!-- 展示的等级贴纸（组员和周榜里能看到） -->
        <RouterLink v-if="stickerShowcase.length" to="/statistics" class="mt-3 flex items-center gap-2" aria-label="展示的贴纸，去成长页的贴纸册修改">
          <img v-for="s in stickerShowcase" :key="s.key" :src="stickerSrc(s.key)" :alt="s.name" :title="s.name" class="h-10 w-10" draggable="false" />
        </RouterLink>
        <!-- 展示的成就（组员能看到） -->
        <RouterLink v-if="stats.data" to="/statistics" class="mt-3 flex items-center gap-1.5" :aria-label="showcase.length ? '展示的成就，去成长页修改' : '挑几个成就展示'">
          <span v-for="b in showcase" :key="b.code" class="inline-flex items-center gap-1 rounded-full bg-gold-light px-2.5 py-1 text-[11px] font-bold text-ink-soft">
            <Icon :icon="b.icon" width="12" />{{ b.title }}
          </span>
          <span v-if="!showcase.length" class="text-[11px] font-semibold text-link">挑 3 个成就展示给组员</span>
        </RouterLink>
      </div>
    </section>

    <div class="space-y-4 px-5 lg:mx-auto lg:max-w-2xl">
      <section class="card divide-y divide-ink-line/60 overflow-hidden">
        <button class="flex w-full items-center gap-3 px-4 py-3.5 text-left" type="button" @click="sheet = 'goal'">
          <Icon icon="lucide:target" width="20" class="text-success" />
          <span class="flex-1 text-sm font-semibold text-ink">每日专注目标</span>
          <span class="text-xs font-bold text-ink-mute">{{ auth.user?.daily_goal_minutes }} 分钟</span>
          <Icon icon="lucide:chevron-right" width="16" class="text-ink-mute" />
        </button>
        <RouterLink to="/timetable" class="flex items-center gap-3 px-4 py-3.5">
          <Icon icon="lucide:calendar-cog" width="20" class="text-primary" />
          <span class="flex-1 text-sm font-semibold text-ink">学期与节次设置</span>
          <span class="text-xs font-bold text-ink-mute">{{ auth.user?.semester }}</span>
          <Icon icon="lucide:chevron-right" width="16" class="text-ink-mute" />
        </RouterLink>
        <button class="flex w-full items-center gap-3 px-4 py-3.5 text-left" type="button" role="switch" :aria-checked="reminderEnabled" @click="toggleReminder">
          <Icon icon="lucide:bell-ring" width="20" class="text-flame" />
          <span class="flex-1">
            <span class="block text-sm font-semibold text-ink">课前提醒</span>
            <span class="block text-[11px] text-ink-mute">页面打开时，上课前 10 分钟提醒</span>
          </span>
          <span class="relative h-6 w-11 rounded-full transition" :class="reminderEnabled ? 'bg-primary' : 'bg-ink-line'">
            <span class="absolute top-0.5 h-5 w-5 rounded-full bg-surface shadow transition-all" :class="reminderEnabled ? 'left-[22px]' : 'left-0.5'" />
          </span>
        </button>
        <RouterLink to="/plans" class="flex items-center gap-3 px-4 py-3.5">
          <Icon icon="lucide:map" width="20" class="text-xp" />
          <span class="flex-1 text-sm font-semibold text-ink">学习计划</span>
          <Icon icon="lucide:chevron-right" width="16" class="text-ink-mute" />
        </RouterLink>
      </section>

      <section class="card divide-y divide-ink-line/60 overflow-hidden">
        <RouterLink to="/settings" class="flex items-center gap-3 px-4 py-3.5">
          <Icon icon="lucide:settings" width="20" class="text-ink-soft" />
          <span class="flex-1">
            <span class="block text-sm font-semibold text-ink">设置</span>
            <span class="block text-[11px] text-ink-mute">账号安全 · 学习时段偏好 · 问题反馈 · 数据导出</span>
          </span>
          <Icon icon="lucide:chevron-right" width="16" class="text-ink-mute" />
        </RouterLink>
        <button class="flex w-full items-center gap-3 px-4 py-3.5 text-left" type="button" @click="logout">
          <Icon icon="lucide:log-out" width="20" class="text-danger" />
          <span class="flex-1 text-sm font-semibold text-danger">退出登录</span>
        </button>
      </section>

      <p class="pb-2 text-center text-[10px] text-ink-mute">学业管家 v3.0 · 课表 × 任务 × 番茄钟 × 成长激励</p>
    </div>

    <BottomSheet :open="sheet === 'avatar'" title="更换头像" @close="sheet = ''">
      <input ref="avatarInput" type="file" accept="image/png,image/jpeg,image/webp" class="hidden" @change="onAvatarFile" />
      <!-- 上传图片：服务器裁成正方形保存 -->
      <button
        class="mb-3 flex w-full items-center gap-3 rounded-[20px] border border-dashed border-ink-line bg-background px-4 py-3 text-left transition hover:border-primary-mid disabled:opacity-50"
        type="button"
        :disabled="uploading"
        @click="pickAvatar"
      >
        <span v-if="auth.user?.avatar_url" class="h-11 w-11 shrink-0 overflow-hidden rounded-full ring-2 ring-primary"><UserAvatar :user="auth.user" class="h-full w-full" /></span>
        <span v-else class="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-primary-light text-primary"><Icon :icon="uploading ? 'lucide:loader-circle' : 'lucide:image-up'" width="20" :class="uploading && 'animate-spin'" /></span>
        <span class="min-w-0 flex-1">
          <b class="block text-sm font-black text-ink">{{ uploading ? '正在上传…' : auth.user?.avatar_url ? '换一张图片' : '上传图片' }}</b>
          <small class="block text-xs text-ink-mute">png / jpg / webp，20MB 以内，选好后可拖动、缩放裁剪</small>
        </span>
        <Icon icon="lucide:chevron-right" width="18" class="text-ink-mute" />
      </button>
      <p class="mb-2 px-1 text-xs font-bold text-ink-mute">{{ auth.user?.avatar_url ? '或改用 emoji（会移除图片）' : '或选一个 emoji' }}</p>
      <div class="grid grid-cols-6 gap-2 pb-2">
        <button
          v-for="a in AVATARS"
          :key="a"
          type="button"
          class="flex aspect-square items-center justify-center rounded-2xl text-3xl transition disabled:opacity-50"
          :class="!auth.user?.avatar_url && auth.user?.avatar === a ? 'bg-primary-light ring-2 ring-primary' : 'bg-background'"
          :disabled="saving || uploading"
          @click="useEmoji(a)"
        >
          {{ a }}
        </button>
      </div>
    </BottomSheet>

    <BottomSheet :open="sheet === 'name'" title="修改昵称" @close="sheet = ''">
      <input v-model="name" class="field" maxlength="40" placeholder="昵称" @keydown.enter="name.trim() && save({ full_name: name.trim() })" />
      <template #footer><button class="btn-primary w-full" type="button" :disabled="saving || !name.trim()" @click="save({ full_name: name.trim() })">保存</button></template>
    </BottomSheet>

    <BottomSheet :open="sheet === 'goal'" title="每日专注目标" subtitle="达成后获得额外 XP，并计入连续打卡" @close="sheet = ''">
      <div class="grid grid-cols-3 gap-2 pb-2">
        <button
          v-for="g in GOALS"
          :key="g"
          type="button"
          class="rounded-2xl border-2 py-4 text-center transition"
          :class="auth.user?.daily_goal_minutes === g ? 'border-primary bg-primary-light text-primary' : 'border-ink-line text-ink'"
          @click="save({ daily_goal_minutes: g }, `每日目标改为 ${g} 分钟`)"
        >
          <p class="num text-xl font-black">{{ g }}</p>
          <p class="text-[10px] font-bold opacity-70">{{ g <= 30 ? '轻松' : g <= 90 ? '认真' : '硬核' }}</p>
        </button>
      </div>
    </BottomSheet>

    <BottomSheet :open="sheet === 'password'" title="修改密码" @close="sheet = ''">
      <div class="space-y-3">
        <input v-model="pwd.old_password" type="password" class="field" placeholder="原密码" autocomplete="current-password" />
        <input v-model="pwd.new_password" type="password" class="field" placeholder="新密码（至少 6 位）" autocomplete="new-password" />
      </div>
      <template #footer><button class="btn-primary w-full" type="button" :disabled="saving" @click="changePassword">确认修改</button></template>
    </BottomSheet>

    <AvatarCropper :file="cropFile" :busy="uploading" @close="cropFile = null" @confirm="uploadCropped" @error="onCropError" />

    <!-- 头像大图 -->
    <Teleport to="body">
      <Transition enter-active-class="transition duration-200" enter-from-class="opacity-0" leave-active-class="transition duration-150" leave-to-class="opacity-0">
        <div v-if="viewer" class="fixed inset-0 z-[80] flex flex-col items-center justify-center gap-6 bg-black/80 p-6 backdrop-blur-sm" role="dialog" aria-modal="true" aria-label="头像大图" @click="viewer = false">
          <UserAvatar :user="auth.user" class="aspect-square w-[min(78vw,20rem)] rounded-full bg-surface text-[8rem] shadow-2xl" />
          <div class="flex gap-3" @click.stop>
            <button class="btn bg-white/15 text-white" type="button" @click="viewer = false; sheet = 'avatar'"><Icon icon="lucide:pencil" width="16" />换头像</button>
            <button class="btn bg-white text-ink" type="button" @click="viewer = false">关闭</button>
          </div>
        </div>
      </Transition>
    </Teleport>
  </div>
</template>
