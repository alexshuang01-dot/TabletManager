<template>
  <div>
    <el-empty v-if="loaded && !list.length" description="你名下暂无设备">
      <el-button type="primary" @click="$router.push('/m/apply')">申请长期配备</el-button>
    </el-empty>
    <div v-for="d in list" :key="d.id" class="card">
      <div class="row">
        <b>{{ d.brand }} {{ d.model }}</b>
        <el-tag :type="STATUS_TAG[d.status]" size="small">{{ STATUS_LABEL[d.status] }}</el-tag>
      </div>
      <div class="meta">编号 {{ d.code }} · SN {{ d.sn }}</div>
      <div class="meta">{{ [d.storage, d.color].filter(Boolean).join(' · ') }}</div>
      <div v-if="d.accessories" class="meta">配件：{{ d.accessories }}</div>
      <div v-if="loanOf(d)" class="loan">
        活动借用 · 预计 {{ loanOf(d)!.due_date }} 归还
        <el-tag v-if="loanOf(d)!.overdue" type="danger" size="small">已逾期</el-tag>
      </div>
      <div v-else-if="d.holder && d.holder.id !== me" class="loan">
        已临时调出给 {{ d.holder.name }} 用于活动，借用结束后会回到你名下
      </div>
      <div v-if="usageOf(d)" class="loan" :class="{ warn: usageOf(d)!.level >= 1 }">
        最后使用：{{ fmtDate(usageOf(d)!.last_used_at) }}（{{ usageOf(d)!.idle_days }} 天前）
        <el-tag v-if="usageOf(d)!.level >= 1" :type="IDLE_LEVEL_TAG[usageOf(d)!.level]" size="small">
          闲置{{ usageOf(d)!.level_label }}
        </el-tag>
        <div v-if="usageOf(d)!.pending_report">已申报闲置，等待管理员处理。点"仍在使用"可撤回。</div>
        <div v-else-if="usageOf(d)!.level >= 1">如果还在使用，请点"仍在使用"确认。</div>
      </div>
      <div class="actions">
        <el-button size="small" @click="showHistory(d)">记录</el-button>
        <template v-if="d.holder?.id === me">
          <el-button v-if="['pending_sign', 'loan_pending'].includes(d.status)" size="small" type="primary" @click="sign(d)">确认签收</el-button>
          <template v-if="usageOf(d)">
            <el-button size="small" type="success" plain @click="confirmUse(d)">仍在使用</el-button>
            <el-button v-if="!usageOf(d)!.pending_report" size="small" type="warning" plain @click="reportIdle(d)">申报闲置</el-button>
          </template>
          <el-button v-if="d.status === 'assigned' || d.status === 'loaned'" size="small" @click="giveBack(d)">归还设备</el-button>
        </template>
      </div>
    </div>

    <el-drawer v-model="historyVisible" title="设备记录" direction="btt" size="70%">
      <HistoryTimeline :items="history" />
    </el-drawer>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { api } from '../../api'
import { auth } from '../../api/client'
import {
  IDLE_LEVEL_TAG, STATUS_LABEL, STATUS_TAG, type Device, type IdleDevice, type Loan, type Transaction,
} from '../../api/types'
import HistoryTimeline from '../../components/HistoryTimeline.vue'

const me = auth.user?.id
const list = ref<Device[]>([])
const loans = ref<Loan[]>([])
const usage = ref<IdleDevice[]>([])
const loaded = ref(false)
async function load() {
  ;[list.value, loans.value, usage.value] = await Promise.all([api.myDevices(), api.myLoans(), api.myUsage()])
  loaded.value = true
}
const loanOf = (d: Device) => loans.value.find((l) => l.device.id === d.id)
const usageOf = (d: Device) => usage.value.find((u) => u.device.id === d.id)
const fmtDate = (s: string) => new Date(s).toLocaleDateString('zh-CN')

async function confirmUse(d: Device) {
  await api.confirmUse(d.id)
  ElMessage.success('已确认，感谢反馈')
  load()
}
async function reportIdle(d: Device) {
  const { value } = await ElMessageBox.prompt(
    '请说明闲置原因，管理员会决定是否回收。申报后设备仍由你保管，直到管理员处理。', `申报闲置 ${d.code}`,
    { confirmButtonText: '提交申报', inputPlaceholder: '如：转岗内勤，暂时用不到', inputValidator: (v) => !!v?.trim() || '请填写原因' },
  )
  await api.reportIdle(d.id, value.trim())
  ElMessage.success('已申报，等待管理员处理')
  load()
}
onMounted(load)

async function sign(d: Device) {
  await ElMessageBox.confirm(
    `请核对实物：${d.brand} ${d.model}，SN ${d.sn}${d.accessories ? `，配件：${d.accessories}` : ''}。确认签收后由你承担保管责任。`,
    '确认签收', { confirmButtonText: '确认签收' },
  )
  await api.sign(d.id); ElMessage.success('签收成功'); load()
}

async function giveBack(d: Device) {
  const title = d.status === 'loaned' ? `归还借用设备 ${d.code}` : `归还 ${d.code}`
  const { value } = await ElMessageBox.prompt('备注（可选）', title, { confirmButtonText: '提交归还' })
  await api.returnDevice(d.id, value || undefined)
  ElMessage.success('已提交，请将设备交给管理员验收'); load()
}

const historyVisible = ref(false)
const history = ref<Transaction[]>([])
async function showHistory(d: Device) { history.value = await api.myDeviceHistory(d.id); historyVisible.value = true }
</script>

<style scoped>
.card { background: #fff; border-radius: 8px; padding: 14px; margin-bottom: 12px; }
.row { display: flex; justify-content: space-between; align-items: center; }
.meta { color: #909399; font-size: 13px; margin-top: 4px; }
.loan { margin-top: 8px; padding: 6px 8px; background: #f4f4f5; border-radius: 4px; font-size: 13px; color: #606266; }
.loan.warn { background: #fdf6ec; color: #b88230; }
.actions { margin-top: 10px; display: flex; justify-content: flex-end; flex-wrap: wrap; gap: 8px 0; }
</style>
