<script setup>
import { reactive, ref, watch } from 'vue'
import dayjs from 'dayjs'
import BottomSheet from '@/components/common/BottomSheet.vue'
import { usePlansStore } from '@/stores/plans'
import { useTimetableStore } from '@/stores/timetable'
import { useUiStore } from '@/stores/ui'
import { todayStr } from '@/utils/dates'

const props = defineProps({ open: { type: Boolean, default: false }, plan: { type: Object, default: null } })
const emit = defineEmits(['close', 'saved'])

const plans = usePlansStore()
const timetable = useTimetableStore()
const ui = useUiStore()
const saving = ref(false)
// undated：不设日期范围（长期的学习路线、以后再排的待办）；exam_id：为哪场考试做的复习（"应考"成就）
const form = reactive({ title: '', goal: '', start_date: '', end_date: '', undated: false, exam_id: null })

watch(
  () => props.open,
  (open) => {
    if (!open) return
    if (!timetable.examsLoaded) timetable.loadExams().catch(() => {})
    Object.assign(form, {
      title: props.plan?.title || '',
      goal: props.plan?.goal || '',
      start_date: props.plan?.start_date || todayStr(),
      end_date: props.plan?.end_date || dayjs().add(13, 'day').format('YYYY-MM-DD'),
      undated: Boolean(props.plan?.undated),
      exam_id: props.plan?.exam_id ?? null,
    })
  },
)

const submit = async () => {
  if (!form.title.trim()) return ui.toast('请输入计划名称', 'warning')
  if (!form.undated && (!form.start_date || !form.end_date)) return ui.toast('请选择开始和结束日期，或勾选"不设日期"', 'warning')
  if (!form.undated && form.end_date < form.start_date) return ui.toast('结束日期不能早于开始日期', 'warning')
  saving.value = true
  try {
    const dates = form.undated ? { undated: true } : { start_date: form.start_date, end_date: form.end_date }
    // 编辑时传 0 表示取消关联
    const exam = form.exam_id || (props.plan ? 0 : null)
    const payload = { title: form.title.trim(), goal: form.goal.trim() || null, ...dates, ...(exam !== null && { exam_id: exam }) }
    const saved = props.plan ? await plans.update(props.plan.id, payload) : await plans.create(payload)
    emit('saved', saved)
    emit('close')
  } catch (error) {
    ui.fail(error)
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <BottomSheet :open="open" :title="plan ? '编辑计划' : '新建学习计划'" @close="emit('close')">
    <form class="space-y-4" @submit.prevent="submit">
      <input v-model="form.title" class="field text-base font-semibold" placeholder="如：高数期末冲刺" maxlength="200" />
      <textarea v-model="form.goal" rows="2" class="field resize-none" placeholder="想达成的目标（可选）" maxlength="500" />
      <div v-if="!form.undated" class="grid grid-cols-2 gap-3">
        <label class="block"><span class="label">开始</span><input v-model="form.start_date" type="date" class="field" /></label>
        <label class="block"><span class="label">结束</span><input v-model="form.end_date" type="date" class="field" /></label>
      </div>
      <label class="flex cursor-pointer items-center gap-2 text-xs font-semibold text-ink-soft">
        <input v-model="form.undated" type="checkbox" class="accent-primary" />
        不设日期（长期路线或以后再排；里面的任务也可以不定日期）
      </label>
      <label v-if="timetable.exams.length || form.exam_id" class="block">
        <span class="label">为哪场考试复习（可选）</span>
        <select v-model="form.exam_id" class="field">
          <option :value="null">不关联</option>
          <option v-for="e in timetable.exams" :key="e.id" :value="e.id">{{ e.title }} · {{ dayjs(e.exam_date).format('M月D日') }}</option>
        </select>
        <span class="mt-1 block text-[11px] text-ink-mute">考试前完成这个计划，计入"应考"成就</span>
      </label>
    </form>
    <template #footer>
      <button class="btn-primary w-full" type="button" :disabled="saving" @click="submit">{{ saving ? '保存中…' : plan ? '保存' : '创建计划' }}</button>
    </template>
  </BottomSheet>
</template>
