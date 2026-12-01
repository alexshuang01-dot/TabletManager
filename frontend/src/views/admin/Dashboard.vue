<template>
  <div v-if="data">
    <el-row :gutter="16">
      <el-col v-for="c in cards" :key="c.label" :xs="12" :sm="8" :md="4">
        <el-card shadow="never" class="stat">
          <div class="num">{{ c.value }}</div>
          <div class="label">{{ c.label }}</div>
        </el-card>
      </el-col>
    </el-row>
    <el-row :gutter="16" style="margin-top: 16px">
      <el-col :md="12">
        <el-card shadow="never" header="待办">
          <p>待审批配备申请：<router-link to="/admin/applications">{{ data.pending_applications }}</router-link></p>
          <p>待审批借用申请：<router-link to="/admin/loans">{{ data.pending_loan_requests }}</router-link></p>
          <p>待销售签收：{{ data.pending_sign }}</p>
          <p>待验收（归还中）：{{ data.returning }}</p>
          <p>待处理闲置申报：<router-link to="/admin/idle?tab=reports">{{ data.pending_idle_reports }}</router-link></p>
          <p>
            闲置达到"建议回收"：
            <router-link to="/admin/idle" :class="{ danger: data.idle_suggest_recall }">{{ data.idle_suggest_recall }}</router-link>
          </p>
          <p>
            借用逾期未还：
            <router-link to="/admin/loans" :class="{ danger: data.overdue_loans }">{{ data.overdue_loans }}</router-link>
          </p>
        </el-card>
      </el-col>
      <el-col :md="12">
        <el-card shadow="never" header="各销售持有设备">
          <el-table :data="data.holders" size="small">
            <el-table-column prop="name" label="销售" />
            <el-table-column prop="count" label="持有数量" width="100" />
          </el-table>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { api } from '../../api'
import type { Dashboard } from '../../api/types'

const data = ref<Dashboard>()
onMounted(async () => { data.value = await api.dashboard() })

const cards = computed(() => {
  const d = data.value!
  return [
    { label: '设备总数', value: d.total },
    { label: '在库', value: d.by_status.in_stock },
    { label: '长期配备', value: d.by_status.assigned },
    { label: '临时借出', value: d.by_status.loaned + d.by_status.loan_pending + d.by_status.loan_returning },
    { label: '闲置预警', value: d.idle_warning },
    { label: '使用率', value: `${(d.utilization * 100).toFixed(1)}%` },
  ]
})
</script>

<style scoped>
.stat { text-align: center; margin-bottom: 16px; }
.num { font-size: 28px; font-weight: 600; font-variant-numeric: tabular-nums; }
.danger { color: #f56c6c; font-weight: 600; }
.label { color: #909399; font-size: 13px; margin-top: 4px; }
</style>
