<template>
  <div>
    <el-radio-group v-model="status" style="margin-bottom: 12px" @change="load">
      <el-radio-button value="pending">待审批</el-radio-button>
      <el-radio-button value="">全部</el-radio-button>
    </el-radio-group>
    <el-table :data="list" border>
      <el-table-column prop="id" label="#" width="60" />
      <el-table-column label="申请人" width="100"><template #default="{ row }">{{ row.applicant.name }}</template></el-table-column>
      <el-table-column prop="reason" label="申请原因" min-width="200" />
      <el-table-column label="申请时间" width="170"><template #default="{ row }">{{ fmtTime(row.created_at) }}</template></el-table-column>
      <el-table-column label="状态" width="90"><template #default="{ row }">{{ APP_STATUS_LABEL[row.status] }}</template></el-table-column>
      <el-table-column label="分配设备" width="150"><template #default="{ row }">{{ row.device?.code || '-' }}</template></el-table-column>
      <el-table-column label="操作" width="150">
        <template #default="{ row }">
          <template v-if="row.status === 'pending'">
            <el-button link type="primary" @click="openApprove(row)">通过并分配</el-button>
            <el-button link type="danger" @click="reject(row)">驳回</el-button>
          </template>
          <span v-else class="muted">{{ row.approve_comment }}</span>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="visible" title="审批通过并指定设备" width="440px">
      <p>申请人：{{ current?.applicant.name }}　原因：{{ current?.reason }}</p>
      <el-select v-model="deviceId" placeholder="选择在库设备" filterable style="width: 100%">
        <el-option v-for="d in stock" :key="d.id" :label="`${d.code}  ${d.brand} ${d.model} ${d.storage || ''}`" :value="d.id" />
      </el-select>
      <el-input v-model="comment" placeholder="审批意见（可选）" style="margin-top: 12px" />
      <template #footer>
        <el-button @click="visible = false">取消</el-button>
        <el-button type="primary" :disabled="!deviceId" @click="approve">确认</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { api, fmtTime } from '../../api'
import { APP_STATUS_LABEL, type Application, type Device } from '../../api/types'

const status = ref('pending')
const list = ref<Application[]>([])
async function load() { list.value = await api.applications(status.value || undefined) }
onMounted(load)

const visible = ref(false)
const current = ref<Application>()
const stock = ref<Device[]>([])
const deviceId = ref<number>()
const comment = ref('')
async function openApprove(a: Application) {
  current.value = a; deviceId.value = undefined; comment.value = ''
  stock.value = await api.devices({ status: 'in_stock' })
  if (!stock.value.length) return ElMessage.warning('当前没有在库设备')
  visible.value = true
}
async function approve() {
  await api.approve(current.value!.id, deviceId.value!, comment.value || undefined)
  ElMessage.success('已通过，等待销售签收')
  visible.value = false; load()
}
async function reject(a: Application) {
  const { value } = await ElMessageBox.prompt('请填写驳回原因', '驳回申请', { inputValidator: (v) => !!v?.trim() || '请填写原因' })
  await api.reject(a.id, value); load()
}
</script>

<style scoped>
.muted { color: #909399; font-size: 12px; }
</style>
