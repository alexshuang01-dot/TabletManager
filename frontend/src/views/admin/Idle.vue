<template>
  <el-tabs v-model="tab" @tab-change="load">
    <el-tab-pane name="devices" label="闲置预警">
      <div class="toolbar">
        <el-radio-group v-model="minLevel" @change="loadDevices">
          <el-radio-button :value="1">预警设备</el-radio-button>
          <el-radio-button :value="0">全部配备中设备</el-radio-button>
        </el-radio-group>
        <span class="muted">
          阈值：<template v-for="(d, i) in thresholds.days" :key="i">{{ thresholds.labels[i] }} ≥{{ d }}天　</template>
        </span>
      </div>
      <el-table :data="devices" border>
        <el-table-column label="设备" width="200">
          <template #default="{ row }">{{ row.device.code }}<div class="muted">{{ row.device.brand }} {{ row.device.model }}</div></template>
        </el-table-column>
        <el-table-column label="配备人" width="100"><template #default="{ row }">{{ row.owner.name }}</template></el-table-column>
        <el-table-column label="最后使用" width="200">
          <template #default="{ row }">{{ fmtDate(row.last_used_at) }}<div class="muted">来源：{{ row.last_used_source }}</div></template>
        </el-table-column>
        <el-table-column label="闲置天数" width="100" sortable :sort-by="(r: IdleDevice) => r.idle_days">
          <template #default="{ row }"><b>{{ row.idle_days }}</b> 天</template>
        </el-table-column>
        <el-table-column label="等级" width="110">
          <template #default="{ row }"><el-tag :type="IDLE_LEVEL_TAG[row.level]" :effect="row.level >= 4 ? 'dark' : 'light'">{{ row.level_label }}</el-tag></template>
        </el-table-column>
        <el-table-column label="销售申报" min-width="160">
          <template #default="{ row }">
            <span v-if="row.pending_report" class="warn">已申报闲置：{{ row.pending_report.reason }}</span>
            <span v-else class="muted">-</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="160">
          <template #default="{ row }">
            <el-button link type="danger" @click="recall(row)">发起回收</el-button>
          </template>
        </el-table-column>
      </el-table>
      <p class="muted">系统只做预警，不会自动回收。销售确认"仍在使用"后闲置天数会清零。</p>
    </el-tab-pane>

    <el-tab-pane name="reports" :label="`闲置申报${pendingCount ? `（${pendingCount}）` : ''}`">
      <el-radio-group v-model="reportStatus" style="margin-bottom: 12px" @change="loadReports">
        <el-radio-button value="pending">待处理</el-radio-button>
        <el-radio-button value="">全部</el-radio-button>
      </el-radio-group>
      <el-table :data="reports" border>
        <el-table-column label="设备" width="200">
          <template #default="{ row }">{{ row.device.code }}<div class="muted">{{ row.device.brand }} {{ row.device.model }}</div></template>
        </el-table-column>
        <el-table-column label="申报人" width="100"><template #default="{ row }">{{ row.employee.name }}</template></el-table-column>
        <el-table-column prop="reason" label="闲置原因" min-width="200" />
        <el-table-column label="申报时间" width="170"><template #default="{ row }">{{ fmtTime(row.created_at) }}</template></el-table-column>
        <el-table-column label="状态" width="100"><template #default="{ row }">{{ IDLE_REPORT_STATUS_LABEL[row.status] }}</template></el-table-column>
        <el-table-column label="操作 / 处理意见" width="200">
          <template #default="{ row }">
            <template v-if="row.status === 'pending'">
              <el-button link type="danger" @click="review(row, 'recall')">回收</el-button>
              <el-button link type="primary" @click="review(row, 'keep')">继续配备</el-button>
            </template>
            <span v-else class="muted">{{ row.reviewer?.name }} {{ row.review_comment || '' }}</span>
          </template>
        </el-table-column>
      </el-table>
    </el-tab-pane>

    <el-tab-pane name="settings" label="预警阈值">
      <el-form label-width="100px" style="max-width: 360px">
        <el-form-item v-for="(label, i) in thresholds.labels" :key="i" :label="label">
          <el-input-number v-model="form[i]" :min="1" :max="3650" /> <span class="unit">天</span>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="saveThresholds">保存</el-button>
        </el-form-item>
      </el-form>
      <p class="muted">闲置天数 = 今天 − 最后使用日期。最后使用日期取签收、销售确认在用、活动借用归还中最晚的一个。</p>
    </el-tab-pane>
  </el-tabs>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { api, fmtTime } from '../../api'
import {
  IDLE_LEVEL_TAG, IDLE_REPORT_STATUS_LABEL, type IdleDevice, type IdleReport, type Thresholds,
} from '../../api/types'

const route = useRoute()
const tab = ref((route.query.tab as string) || 'devices')
const minLevel = ref(1)
const devices = ref<IdleDevice[]>([])
const reportStatus = ref('pending')
const reports = ref<IdleReport[]>([])
const thresholds = ref<Thresholds>({ days: [], labels: [] })
const form = ref<number[]>([])
const pendingCount = ref(0)

const fmtDate = (s: string) => new Date(s).toLocaleDateString('zh-CN')

async function loadDevices() { devices.value = await api.idleDevices(minLevel.value) }
async function loadReports() { reports.value = await api.idleReports(reportStatus.value || undefined) }
async function loadThresholds() {
  thresholds.value = await api.thresholds()
  form.value = [...thresholds.value.days]
}
async function load() {
  api.dashboard().then((d) => { pendingCount.value = d.pending_idle_reports })
  if (!thresholds.value.days.length) await loadThresholds()
  if (tab.value === 'devices') await loadDevices()
  else if (tab.value === 'reports') await loadReports()
}
onMounted(load)

async function recall(row: IdleDevice) {
  const { value } = await ElMessageBox.prompt(
    `回收 ${row.owner.name} 的 ${row.device.code}（已闲置 ${row.idle_days} 天）`, '发起回收',
    { inputValue: `闲置 ${row.idle_days} 天`, inputValidator: (v) => !!v?.trim() || '请填写原因' },
  )
  await api.recall(row.device.id, value)
  ElMessage.success('已发起回收，设备交回后在设备档案中验收入库')
  load()
}

async function review(r: IdleReport, decision: 'recall' | 'keep') {
  const title = decision === 'recall' ? `回收 ${r.device.code}` : `继续配备 ${r.device.code}`
  const { value } = await ElMessageBox.prompt('处理意见（可选）', title)
  await api.reviewIdle(r.id, decision, value || undefined)
  ElMessage.success(decision === 'recall' ? '已发起回收' : '已处理')
  load()
}

async function saveThresholds() {
  await api.saveThresholds(form.value)
  ElMessage.success('已保存')
  await loadThresholds()
}
</script>

<style scoped>
.toolbar { display: flex; align-items: center; gap: 16px; margin-bottom: 12px; flex-wrap: wrap; }
.muted { color: #909399; font-size: 12px; }
.warn { color: #e6a23c; font-size: 13px; }
.unit { margin-left: 8px; color: #606266; }
</style>
