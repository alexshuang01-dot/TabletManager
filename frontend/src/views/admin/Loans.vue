<template>
  <el-tabs v-model="tab" @tab-change="load">
    <!-- 借用申请 -->
    <el-tab-pane name="requests" :label="`借用申请${pendingCount ? `（${pendingCount}）` : ''}`">
      <el-radio-group v-model="reqStatus" style="margin-bottom: 12px" @change="loadRequests">
        <el-radio-button value="pending">待审批</el-radio-button>
        <el-radio-button value="">全部</el-radio-button>
      </el-radio-group>
      <el-table :data="requests" border>
        <el-table-column prop="id" label="#" width="60" />
        <el-table-column label="申请人" width="90"><template #default="{ row }">{{ row.applicant.name }}</template></el-table-column>
        <el-table-column label="活动" min-width="180">
          <template #default="{ row }">
            <b>{{ row.activity.name }}</b>
            <div class="muted">{{ row.activity.activity_date }} · {{ row.activity.location || '地点未填' }}</div>
          </template>
        </el-table-column>
        <el-table-column label="借用期间" width="200">
          <template #default="{ row }">{{ row.start_date }} ~ {{ row.due_date }}</template>
        </el-table-column>
        <el-table-column prop="quantity" label="数量" width="60" />
        <el-table-column label="使用人员 / 备注" min-width="160">
          <template #default="{ row }">
            {{ row.users || '-' }}<div v-if="row.remark" class="muted">{{ row.remark }}</div>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="90">
          <template #default="{ row }">{{ LOAN_REQ_STATUS_LABEL[row.status] }}</template>
        </el-table-column>
        <el-table-column label="操作 / 已分配" width="200">
          <template #default="{ row }">
            <template v-if="row.status === 'pending'">
              <el-button link type="primary" @click="openApprove(row)">审批分配</el-button>
              <el-button link type="danger" @click="reject(row)">驳回</el-button>
            </template>
            <template v-else>
              <div v-for="l in row.loans" :key="l.id" class="muted">{{ l.device.code }} · {{ LOAN_STATUS_LABEL[l.status] }}</div>
              <div v-if="row.approve_comment" class="muted">{{ row.approve_comment }}</div>
            </template>
          </template>
        </el-table-column>
      </el-table>
    </el-tab-pane>

    <!-- 借出中 -->
    <el-tab-pane name="loans" :label="`借出中${overdueCount ? `（逾期 ${overdueCount}）` : ''}`">
      <el-table :data="loans" border>
        <el-table-column label="设备" width="200">
          <template #default="{ row }">{{ row.device.code }}<div class="muted">{{ row.device.brand }} {{ row.device.model }}</div></template>
        </el-table-column>
        <el-table-column label="借用人" width="90"><template #default="{ row }">{{ row.borrower.name }}</template></el-table-column>
        <el-table-column label="原配备人" width="100">
          <template #default="{ row }">{{ row.original_owner?.name || '库存' }}</template>
        </el-table-column>
        <el-table-column label="申请" width="70"><template #default="{ row }">#{{ row.request_id }}</template></el-table-column>
        <el-table-column label="预计归还" width="150">
          <template #default="{ row }">
            {{ row.due_date }} <el-tag v-if="row.overdue" type="danger" size="small">逾期</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="90"><template #default="{ row }">{{ LOAN_STATUS_LABEL[row.status] }}</template></el-table-column>
        <el-table-column label="操作" min-width="140">
          <template #default="{ row }">
            <el-button v-if="row.status === 'pending_sign'" link type="warning" @click="cancelLoan(row)">撤销借出</el-button>
            <el-button v-else link type="success" @click="acceptLoan(row)">验收归还</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-tab-pane>

    <!-- 活动 -->
    <el-tab-pane name="activities" label="活动">
      <el-table :data="activities" border>
        <el-table-column prop="name" label="活动名称" min-width="180" />
        <el-table-column prop="activity_date" label="活动日期" width="120" />
        <el-table-column prop="location" label="地点" min-width="140" />
        <el-table-column prop="request_count" label="申请数" width="80" />
        <el-table-column prop="device_count" label="借出设备" width="90" />
        <el-table-column prop="active_count" label="未归还" width="80" />
      </el-table>
    </el-tab-pane>
  </el-tabs>

  <el-dialog v-model="approveVisible" title="审批并分配设备" width="560px">
    <template v-if="current">
      <p>
        <b>{{ current.applicant.name }}</b> 申请 <b>{{ current.quantity }}</b> 台，
        用于「{{ current.activity.name }}」，{{ current.start_date }} ~ {{ current.due_date }}
      </p>
      <el-select v-model="picked" multiple filterable :multiple-limit="current.quantity" placeholder="选择设备" style="width: 100%">
        <el-option-group label="在库设备">
          <el-option v-for="d in stock" :key="d.id" :label="`${d.code}  ${d.brand} ${d.model} ${d.storage || ''}`" :value="d.id" />
        </el-option-group>
        <el-option-group label="长期配备中（临时调出，借用结束后归还原配备人）">
          <el-option
            v-for="d in assigned" :key="d.id" :value="d.id"
            :disabled="d.owner?.id === current.applicant.id"
            :label="`${d.code}  ${d.brand} ${d.model} · ${d.owner?.name}配备`"
          />
        </el-option-group>
      </el-select>
      <p class="muted">已选 {{ picked.length }} / {{ current.quantity }} 台，可少于申请数量</p>
      <el-input v-model="comment" placeholder="审批意见（可选）" />
    </template>
    <template #footer>
      <el-button @click="approveVisible = false">取消</el-button>
      <el-button type="primary" :disabled="!picked.length" @click="approve">确认分配</el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { api } from '../../api'
import {
  LOAN_REQ_STATUS_LABEL, LOAN_STATUS_LABEL,
  type ActivitySummary, type Device, type Loan, type LoanRequest,
} from '../../api/types'

const tab = ref('requests')
const reqStatus = ref('pending')
const requests = ref<LoanRequest[]>([])
const loans = ref<Loan[]>([])
const activities = ref<ActivitySummary[]>([])
const pendingCount = ref(0)
const overdueCount = ref(0)

async function loadRequests() { requests.value = await api.loanRequests(reqStatus.value || undefined) }
async function loadLoans() { loans.value = await api.loans() }
async function loadCounts() {
  const d = await api.dashboard()
  pendingCount.value = d.pending_loan_requests
  overdueCount.value = d.overdue_loans
}
async function load() {
  loadCounts()
  if (tab.value === 'requests') await loadRequests()
  else if (tab.value === 'loans') await loadLoans()
  else activities.value = await api.activities()
}
onMounted(load)

// 审批
const approveVisible = ref(false)
const current = ref<LoanRequest>()
const stock = ref<Device[]>([])
const assigned = ref<Device[]>([])
const picked = ref<number[]>([])
const comment = ref('')
async function openApprove(r: LoanRequest) {
  current.value = r; picked.value = []; comment.value = ''
  ;[stock.value, assigned.value] = await Promise.all([
    api.devices({ status: 'in_stock' }), api.devices({ status: 'assigned' }),
  ])
  approveVisible.value = true
}
async function approve() {
  await api.approveLoan(current.value!.id, picked.value, comment.value || undefined)
  ElMessage.success('已分配，等待借用人签收')
  approveVisible.value = false
  load()
}
async function reject(r: LoanRequest) {
  const { value } = await ElMessageBox.prompt('请填写驳回原因', '驳回借用申请', {
    inputValidator: (v) => !!v?.trim() || '请填写原因',
  })
  await api.rejectLoan(r.id, value); load()
}

async function cancelLoan(l: Loan) {
  await ElMessageBox.confirm(`撤销 ${l.device.code} 的借出？设备将回到${l.original_owner?.name || '库存'}。`, '确认')
  await api.cancelLoan(l.device.id); ElMessage.success('已撤销'); load()
}
async function acceptLoan(l: Loan) {
  await ElMessageBox.confirm(
    `确认 ${l.device.code} 已交回且验收合格？验收后设备将回到${l.original_owner?.name ? `「${l.original_owner.name}」的长期配备` : '库存'}。`,
    '验收归还',
  )
  await api.acceptLoan(l.device.id); ElMessage.success('已验收'); load()
}
</script>

<style scoped>
.muted { color: #909399; font-size: 12px; }
</style>
