<template>
  <div>
    <el-empty v-if="!holdings.devices.length" description="名下没有设备" :image-size="60" />
    <el-table v-else :data="holdings.devices" size="small" border>
      <el-table-column prop="code" label="设备编号" width="150" />
      <el-table-column label="型号" min-width="120">
        <template #default="{ row }">{{ row.brand }} {{ row.model }}</template>
      </el-table-column>
      <el-table-column label="状态" width="100">
        <template #default="{ row }">
          <el-tag :type="STATUS_TAG[row.status]" size="small">{{ STATUS_LABEL[row.status] }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="关系" width="120">
        <template #default="{ row }">
          <span v-if="row.owner?.id === employeeId && row.holder?.id !== employeeId">配备，借给{{ row.holder?.name }}</span>
          <span v-else-if="row.owner?.id === employeeId">长期配备</span>
          <span v-else-if="row.status === 'pending_sign'">配备待签收</span>
          <span v-else>临时借用</span>
        </template>
      </el-table-column>
    </el-table>
    <p v-if="holdings.pending_applications || holdings.pending_loan_requests" class="muted">
      待审批：配备申请 {{ holdings.pending_applications }} 条，借用申请 {{ holdings.pending_loan_requests }} 条
    </p>
  </div>
</template>

<script setup lang="ts">
import { STATUS_LABEL, STATUS_TAG, type Holdings } from '../api/types'

defineProps<{ holdings: Holdings; employeeId: number }>()
</script>

<style scoped>
.muted { color: #909399; font-size: 12px; margin-top: 8px; }
</style>
