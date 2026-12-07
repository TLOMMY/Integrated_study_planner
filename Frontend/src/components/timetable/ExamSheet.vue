<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import dayjs from 'dayjs'
import { Icon } from '@iconify/vue'
import BottomSheet from '@/components/common/BottomSheet.vue'
import ExamImport from './ExamImport.vue'
import { useTimetableStore } from '@/stores/timetable'
import { useUiStore } from '@/stores/ui'
import { aiRoute, examDaysText } from './examAi'
import { EXAMPLES, parseExamLine } from '@/utils/quickLine'
import { suggestExamName } from '@/utils/examName'

const props = defineProps({
  open: { type: Boolean, default: false },
  // 打开时直接编辑某场考试（传 'new' 新建，'import' 导入考试安排）
  initial: { type: [Object, String], default: null },
})
const emit = defineEmits(['close'])
const router = useRouter()
const timetable = useTimetableStore()
const ui = useUiStore()

const view = ref('list') // list | edit | import
const editingId = ref(null)
const saving = ref(false)
const showPast = ref(false)
const form = reactive({ title: '', subject: '', exam_date: '', start_time: '', end_time: '', location: '', note: '' })

const startEdit = (exam = null) => {
  editingId.value = exam?.id || null
  Object.assign(form, {
    title: exam?.title || '',
    subject: exam?.subject || '',
    exam_date: exam?.exam_date || dayjs().add(7, 'day').format('YYYY-MM-DD'),
    start_time: exam?.start_time || '',
    end_time: exam?.end_time || '',
    location: exam?.location || '',
    note: exam?.note || '',
  })
  // 编辑已有考试时名称视为手动写过，不会被自动改掉
  titleTouched.value = Boolean(exam?.title)
  view.value = 'edit'
}

watch(
  () => props.open,
  (open) => {
    if (!open) return
    view.value = 'list'
    timetable.loadExams().catch((e) => ui.fail(e, '考试加载失败'))
    if (props.initial === 'new') startEdit()
    else if (props.initial === 'import') view.value = 'import'
    else if (props.initial && typeof props.initial === 'object') startEdit(props.initial)
  },
)

// ---------------------------------------------------------------- 科目 → 考试名称
// 名称还没手动改过：跟着科目、日期自动填；手动写过就不覆盖，只在下方给一个可点的建议
const titleTouched = ref(false)
const suggested = computed(() =>
  suggestExamName(form.subject, form.exam_date, timetable.meta?.semester_start, timetable.meta?.total_weeks),
)
watch(suggested, (name) => {
  if (view.value === 'edit' && !titleTouched.value && name) form.title = name
})
const nameHint = computed(() => (titleTouched.value && suggested.value && form.title.trim() !== suggested.value ? suggested.value : ''))
const useHint = () => {
  form.title = suggested.value
  titleTouched.value = false
}

const submit = async () => {
  // 名称没填时用科目当名称；两个都空才提示
  const title = form.title.trim() || form.subject.trim()
  if (!title) return ui.toast('请填写科目或考试名称', 'warning')
  if (!form.exam_date) return ui.toast('请选择考试日期', 'warning')
  if (form.end_time && form.start_time && form.end_time <= form.start_time) return ui.toast('结束时间要晚于开始时间', 'warning')
  saving.value = true
  try {
    await timetable.saveExam({ ...form, title }, editingId.value)
    view.value = 'list'
  } catch (e) {
    ui.fail(e)
  } finally {
    saving.value = false
  }
}

const remove = async (exam) => {
  if (await timetable.removeExam(exam).catch(ui.fail)) view.value = 'list'
}

// ---------------------------------------------------------------- 列表页顶部：一行添加考试
const quickLine = ref('')
const quick = computed(() => (quickLine.value.trim() ? parseExamLine(quickLine.value) : null))
const quickAdd = async () => {
  if (!quickLine.value.trim()) return startEdit()
  if (!quick.value.ok) return ui.toast(quick.value.error, 'warning', 3600)
  saving.value = true
  try {
    await timetable.saveExam(quick.value.data, null)
    quickLine.value = ''
    ui.success('已添加考试')
  } catch (e) {
    ui.fail(e)
  } finally {
    saving.value = false
  }
}

const askAi = (exam) => {
  emit('close')
  router.push(aiRoute(exam))
}
</script>

<template>
  <BottomSheet
    :open="open"
    :title="{ edit: editingId ? '编辑考试' : '添加考试', import: '导入考试安排' }[view] || '考试倒计时'"
    :subtitle="{ list: '3 天内的考试会标红提醒', import: '从教务系统、通知或截图里一次导入整学期的考试' }[view] || ''"
    @close="emit('close')"
  >
    <template v-if="view === 'import'">
      <button class="-mt-1 mb-2 flex items-center gap-0.5 text-xs font-bold text-ink-mute" type="button" @click="view = 'list'">
        <Icon icon="lucide:chevron-left" width="14" />考试列表
      </button>
      <ExamImport @done="view = 'list'" />
    </template>

    <!-- 列表 -->
    <div v-else-if="view === 'list'" class="space-y-2">
      <!-- 一行添加：名称 日期 时间 考场 -->
      <form class="space-y-1.5 pb-1" @submit.prevent="quickAdd">
        <div class="flex items-center gap-2">
   <input v-model="quickLine" class="field min-w-0 flex-1 py-2.5 text-sm font-semibold" :placeholder="`如：${EXAMPLES.exam}`" maxlength="200" enterkeyhint="done" aria-label="一句话添加考试" />
   <button class="btn-primary shrink-0 px-3.5 py-2.5" type="submit" :disabled="saving" aria-label="添加考试"><Icon icon="lucide:plus" width="18" /></button>
        </div>
        <div v-if="quick" class="flex min-h-[24px] flex-wrap items-center gap-1.5 px-1" aria-live="polite">
   <template v-if="quick.ok">
     <span class="max-w-full truncate rounded-full bg-primary-light px-2.5 py-0.5 text-xs font-bold text-primary">{{ quick.data.title }}</span>
     <span v-for="t in quick.tokens" :key="t.text" class="inline-flex items-center gap-1 rounded-full bg-background px-2.5 py-0.5 text-xs font-semibold text-ink-soft"><Icon :icon="t.icon" width="12" />{{ t.text }}</span>
   </template>
          <span v-else class="flex items-center gap-1 text-xs font-semibold text-danger"><Icon icon="lucide:circle-alert" width="13" />{{ quick.error }}</span>
 </div>
        <p v-else class="px-1 text-[11px] text-ink-mute">名称 + 日期 + 时间 + 考场，用空格分开；要写备注、科目点下面的「添加考试」</p>
      </form>
      <button
        v-if="!timetable.exams.length"
        class="flex w-full items-center gap-3 rounded-[22px] border border-dashed border-primary-mid bg-primary-light/60 px-4 py-4 text-left"
        type="button"
        @click="view = 'import'"
      >
        <span class="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-primary text-on-primary"><Icon icon="lucide:file-down" width="19" /></span>
        <span class="min-w-0 flex-1">
          <b class="block text-sm font-black text-ink">还没有考试 · 导入考试安排</b>
          <small class="block text-xs text-ink-soft">粘贴教务通知、上传表格或截图，一次加好整学期</small>
        </span>
        <Icon icon="lucide:chevron-right" width="18" class="text-primary" />
      </button>
      <article
        v-for="exam in timetable.exams"
        :key="exam.id"
        class="rounded-3xl border p-3.5"
        :class="exam.urgent ? 'border-danger/30 bg-danger-light' : 'border-ink-line/70 bg-surface'"
      >
        <div class="flex items-start gap-3">
          <div class="flex h-14 w-14 shrink-0 flex-col items-center justify-center rounded-2xl" :class="exam.urgent ? 'bg-danger text-on-danger' : 'bg-primary-light text-primary'">
            <template v-if="exam.days_left > 1">
              <span class="num text-xl font-black leading-none">{{ exam.days_left }}</span>
              <span class="mt-0.5 text-[10px] font-bold">天</span>
            </template>
            <span v-else class="text-sm font-black">{{ examDaysText(exam) }}</span>
          </div>
          <button class="min-w-0 flex-1 text-left" type="button" @click="startEdit(exam)">
            <p class="truncate text-sm font-black text-ink">{{ exam.title }}</p>
            <p class="num mt-0.5 text-xs text-ink-soft">{{ dayjs(exam.exam_date).format('M月D日') }} {{ exam.weekday }}<template v-if="exam.start_time"> · {{ exam.start_time }}<template v-if="exam.end_time">-{{ exam.end_time }}</template></template></p>
            <p v-if="exam.location || exam.subject" class="mt-0.5 truncate text-[11px] text-ink-mute">{{ [exam.subject, exam.location].filter(Boolean).join(' · ') }}</p>
          </button>
        </div>
        <button class="mt-2.5 flex w-full items-center justify-center gap-1.5 rounded-2xl bg-primary-light py-2 text-xs font-bold text-primary" type="button" @click="askAi(exam)">
          <Icon icon="lucide:sparkles" width="14" />让 AI 排复习计划
        </button>
      </article>

      <div v-if="timetable.pastExams.length" class="pt-2">
        <button class="flex items-center gap-1 text-xs font-bold text-ink-mute" type="button" :aria-expanded="showPast" @click="showPast = !showPast">
          <Icon :icon="showPast ? 'lucide:chevron-down' : 'lucide:chevron-right'" width="14" />已结束（{{ timetable.pastExams.length }}）
        </button>
        <ul v-if="showPast" class="mt-2 space-y-1.5">
          <li v-for="exam in timetable.pastExams" :key="exam.id" class="flex items-center gap-2 rounded-2xl bg-background px-3 py-2 text-xs">
            <span class="min-w-0 flex-1 truncate font-semibold text-ink-soft">{{ exam.title }}</span>
            <span class="num text-ink-mute">{{ dayjs(exam.exam_date).format('M/D') }}</span>
            <button class="text-ink-mute" type="button" :aria-label="`删除${exam.title}`" @click="remove(exam)"><Icon icon="lucide:trash-2" width="14" /></button>
          </li>
        </ul>
      </div>
    </div>

    <!-- 编辑 -->
    <form v-else class="space-y-3" @submit.prevent="submit">
      <label class="block">
        <span class="label">科目</span>
        <input v-model="form.subject" class="field" maxlength="80" list="exam-subjects" placeholder="如 离散数学（选了会自动填考试名称）" />
        <datalist id="exam-subjects"><option v-for="n in timetable.courseNames" :key="n" :value="n" /></datalist>
      </label>
      <label class="block">
        <span class="label">考试名称（可不填，默认用科目）</span>
        <input v-model="form.title" class="field" maxlength="100" placeholder="如 高等数学期末" @input="titleTouched = true" />
        <button
          v-if="nameHint"
          type="button"
          class="mt-1.5 inline-flex items-center gap-1 rounded-full bg-primary-light px-2.5 py-1 text-xs font-bold text-primary"
          @click="useHint"
        >
          <Icon icon="lucide:sparkles" width="12" />用「{{ nameHint }}」
        </button>
      </label>
      <label class="block">
        <span class="label">日期</span>
        <input v-model="form.exam_date" type="date" class="field" />
      </label>
      <div class="grid grid-cols-2 gap-3">
        <label class="block">
          <span class="label">开始时间（可选）</span>
          <input v-model="form.start_time" type="time" class="field" />
        </label>
        <label class="block">
          <span class="label">结束时间（可选）</span>
          <input v-model="form.end_time" type="time" class="field" />
        </label>
      </div>
      <label class="block">
        <span class="label">地点（可选）</span>
        <input v-model="form.location" class="field" maxlength="100" placeholder="考场" />
      </label>
      <label class="block">
        <span class="label">备注（可选）</span>
        <textarea v-model="form.note" class="field min-h-[72px]" maxlength="500" placeholder="考试范围、需带的东西…" />
      </label>
    </form>

    <template v-if="view !== 'import'" #footer>
      <div v-if="view === 'list'" class="grid grid-cols-[auto_1fr] gap-2.5">
        <button class="btn-ghost" type="button" @click="view = 'import'"><Icon icon="lucide:file-down" width="16" />导入</button>
        <button class="btn-primary" type="button" @click="startEdit()"><Icon icon="lucide:plus" width="16" />添加考试</button>
      </div>
      <div v-else class="grid gap-3" :class="editingId ? 'grid-cols-3' : 'grid-cols-2'">
        <button v-if="editingId" class="btn-danger" type="button" @click="remove({ id: editingId, title: form.title })"><Icon icon="lucide:trash-2" width="16" />删除</button>
        <button class="btn-ghost" type="button" @click="view = 'list'">返回</button>
        <button class="btn-primary" type="button" :disabled="saving" @click="submit">{{ saving ? '保存中…' : '保存' }}</button>
      </div>
    </template>
  </BottomSheet>
</template>
