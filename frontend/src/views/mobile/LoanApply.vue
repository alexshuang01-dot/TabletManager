<template>
  <div class="card">
    <el-form ref="formRef" :model="form" :rules="rules" label-position="top">
      <el-form-item label="活动名称" prop="activity_name">
        <el-input v-model="form.activity_name" placeholder="如：春季车展" maxlength="128" />
      </el-form-item>
      <el-form-item label="活动日期" prop="activity_date">
        <el-date-picker v-model="form.activity_date" value-format="YYYY-MM-DD" style="width: 100%" :editable="false" />
      </el-form-item>
      <el-form-item label="活动地点">
        <el-input v-model="form.location" maxlength="255" />
      </el-form-item>
      <div class="two">
        <el-form-item label="借用开始日期" prop="start_date">
          <el-date-picker v-model="form.start_date" value-format="YYYY-MM-DD" style="width: 100%" :editable="false" />
        </el-form-item>
        <el-form-item label="预计归还日期" prop="due_date">
          <el-date-picker v-model="form.due_date" value-format="YYYY-MM-DD" style="width: 100%" :editable="false" />
        </el-form-item>
      </div>
      <el-form-item label="借用数量" prop="quantity">
        <el-input-number v-model="form.quantity" :min="1" :max="50" />
      </el-form-item>
      <el-form-item label="使用人员">
        <el-input v-model="form.users" placeholder="实际使用设备的人员" maxlength="255" />
      </el-form-item>
      <el-form-item label="备注">
        <el-input v-model="form.remark" type="textarea" :rows="2" maxlength="500" />
      </el-form-item>
      <el-button type="primary" style="width: 100%" :loading="submitting" @click="submit">提交借用申请</el-button>
    </el-form>
  </div>
</template>

<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { api } from '../../api'

const router = useRouter()
const formRef = ref<FormInstance>()
const submitting = ref(false)
const today = new Date().toISOString().slice(0, 10)
const form = reactive({
  activity_name: '', activity_date: '', location: '',
  start_date: today, due_date: '', quantity: 1, users: '', remark: '',
})
const required = { required: true, message: '必填', trigger: 'change' }
const rules: FormRules = {
  activity_name: [required], activity_date: [required], start_date: [required], quantity: [required],
  due_date: [required, {
    validator: (_r, v, cb) => (v && form.start_date && v < form.start_date ? cb(new Error('不能早于借用开始日期')) : cb()),
    trigger: 'change',
  }],
}

async function submit() {
  await formRef.value?.validate()
  submitting.value = true
  try {
    await api.applyLoan({
      ...form,
      activity_name: form.activity_name.trim(),
      location: form.location || null, users: form.users || null, remark: form.remark || null,
    })
    ElMessage.success('已提交，等待管理员审批')
    router.push({ path: '/m/applications', query: { tab: 'loan' } })
  } finally { submitting.value = false }
}
</script>

<style scoped>
.card { background: #fff; border-radius: 8px; padding: 14px; }
.two { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
</style>
