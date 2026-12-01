<template>
  <div class="card">
    <el-form label-position="top">
      <el-form-item label="申请原因">
        <el-input v-model="reason" type="textarea" :rows="4" maxlength="500" show-word-limit placeholder="例如：新入职，需要平板做客户演示" />
      </el-form-item>
      <el-button type="primary" style="width: 100%" :disabled="!reason.trim()" :loading="submitting" @click="submit">提交申请</el-button>
    </el-form>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { api } from '../../api'

const router = useRouter()
const reason = ref('')
const submitting = ref(false)
async function submit() {
  submitting.value = true
  try {
    await api.apply(reason.value.trim())
    ElMessage.success('已提交，等待管理员审批')
    router.push({ path: '/m/applications', query: { tab: 'assign' } })
  } finally { submitting.value = false }
}
</script>

<style scoped>
.card { background: #fff; border-radius: 8px; padding: 14px; }
</style>
