<template>
  <div v-if="ov" class="stats">
    <div class="head">
      <el-radio-group v-model="months" size="small" @change="loadTrend">
        <el-radio-button :value="6">近 6 个月</el-radio-button>
        <el-radio-button :value="12">近 12 个月</el-radio-button>
        <el-radio-button :value="24">近 24 个月</el-radio-button>
      </el-radio-group>
      <el-button size="small" @click="exportDevices">导出设备台账</el-button>
    </div>

    <!-- 指标 -->
    <div class="kpis">
      <div v-for="k in kpis" :key="k.label" class="kpi">
        <div class="kpi-value">{{ k.value }}</div>
        <div class="kpi-label">{{ k.label }}</div>
        <div v-if="k.sub" class="kpi-sub">{{ k.sub }}</div>
      </div>
    </div>

    <!-- 趋势 -->
    <div class="row">
      <el-card shadow="never" class="col">
        <template #header>
          <div class="card-head"><span>设备使用率（月末）</span><span class="hint">长期配备 + 临时借出 ÷ 未报废设备</span></div>
        </template>
        <EChart :option="utilOption" />
      </el-card>
      <el-card shadow="never" class="col">
        <template #header>
          <div class="card-head">
            <span>月度设备流转（台次）</span>
            <el-radio-group v-model="activityView" size="small">
              <el-radio-button value="chart">图表</el-radio-button>
              <el-radio-button value="table">数据表</el-radio-button>
            </el-radio-group>
          </div>
        </template>
        <EChart v-if="activityView === 'chart'" :option="activityOption" />
        <el-table v-else :data="trend" size="small" height="280">
          <el-table-column prop="month" label="月份" />
          <el-table-column v-for="s in ACTIVITY" :key="s.key" :prop="s.key" :label="s.label" align="right" />
        </el-table>
      </el-card>
    </div>

    <!-- 分布 -->
    <div class="row">
      <el-card shadow="never" class="col">
        <template #header>设备状态分布</template>
        <EChart :option="statusOption" :height="`${Math.max(160, statusRows.length * 36 + 40)}px`" />
      </el-card>
      <el-card shadow="never" class="col">
        <template #header>各部门持有设备（当前持有人所在部门）</template>
        <EChart v-if="ov.by_department.length" :option="deptOption" :height="`${Math.max(160, ov.by_department.length * 36 + 40)}px`" />
        <el-empty v-else description="暂无设备在员工手中" :image-size="60" />
      </el-card>
    </div>

    <div class="row">
      <el-card shadow="never" class="col">
        <template #header>型号分布（不含报废）</template>
        <el-table :data="ov.by_model" size="small" max-height="320">
          <el-table-column prop="model" label="型号" min-width="160" />
          <el-table-column prop="total" label="台数" width="70" align="right" />
          <el-table-column prop="in_use" label="使用中" width="80" align="right" />
          <el-table-column label="使用率" width="160">
            <template #default="{ row }">
              <div class="meter"><div class="meter-fill" :style="{ width: pct(row.in_use / row.total) }" /></div>
              <span class="meter-text">{{ pct(row.in_use / row.total) }}</span>
            </template>
          </el-table-column>
        </el-table>
      </el-card>
      <el-card shadow="never" class="col">
        <template #header>销售持有情况</template>
        <el-table :data="ov.holders" size="small" max-height="320">
          <el-table-column prop="name" label="姓名" width="90" />
          <el-table-column prop="department" label="部门" min-width="100" />
          <el-table-column prop="owned" label="长期配备" width="90" align="right" />
          <el-table-column prop="borrowing" label="借用中" width="80" align="right" />
          <el-table-column label="最长闲置" width="100" align="right">
            <template #default="{ row }">{{ row.max_idle_days == null ? '-' : `${row.max_idle_days} 天` }}</template>
          </el-table-column>
        </el-table>
      </el-card>
    </div>

    <!-- 流转记录 -->
    <el-card shadow="never">
      <template #header>
        <div class="card-head"><span>设备流转记录</span><el-button size="small" @click="exportTx">导出 Excel</el-button></div>
      </template>
      <div class="filters">
        <el-select v-model="tx.employee_id" placeholder="相关人员" clearable filterable style="width: 140px" @change="searchTx(1)">
          <el-option v-for="e in people" :key="e.id" :label="e.active ? e.name : `${e.name}（已停用）`" :value="e.id" />
        </el-select>
        <el-input v-model="tx.q" placeholder="设备编号 / SN / 型号" clearable style="width: 190px" @change="searchTx(1)" />
        <el-select v-model="tx.action" placeholder="全部操作" clearable style="width: 130px" @change="searchTx(1)">
          <el-option v-for="(l, k) in ACTION_LABEL" :key="k" :label="l" :value="k" />
        </el-select>
        <el-date-picker v-model="txRange" type="daterange" value-format="YYYY-MM-DD" start-placeholder="开始日期"
          end-placeholder="结束日期" style="width: 260px" @change="searchTx(1)" />
      </div>
      <el-table :data="txItems" size="small" v-loading="txLoading">
        <el-table-column label="时间" width="150"><template #default="{ row }">{{ fmtTime(row.created_at) }}</template></el-table-column>
        <el-table-column label="设备" width="200">
          <template #default="{ row }">{{ row.device.code }} <span class="muted">{{ row.device.model }}</span></template>
        </el-table-column>
        <el-table-column label="操作" width="90"><template #default="{ row }">{{ ACTION_LABEL[row.action] || row.action }}</template></el-table-column>
        <el-table-column label="状态变化" width="170">
          <template #default="{ row }">{{ STATUS_LABEL[row.from_status] || '—' }} → {{ STATUS_LABEL[row.to_status] }}</template>
        </el-table-column>
        <el-table-column label="持有人变化" width="150">
          <template #default="{ row }">{{ row.from_holder?.name || '库房' }} → {{ row.to_holder?.name || '库房' }}</template>
        </el-table-column>
        <el-table-column label="操作人" width="80"><template #default="{ row }">{{ row.operator.name }}</template></el-table-column>
        <el-table-column prop="reason" label="原因" min-width="160" show-overflow-tooltip />
      </el-table>
      <el-pagination v-model:current-page="txPage" :page-size="PAGE_SIZE" :total="txTotal" layout="total, prev, pager, next"
        class="pager" @current-change="searchTx" />
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { api, fmtTime, saveBlob } from '../../api'
import { C, axisCommon, tooltipCommon } from '../../api/chartTheme'
import {
  ACTION_LABEL, STATUS_LABEL, type EmployeeAdmin, type Overview, type TrendPoint, type TxFilter, type TxRecord,
} from '../../api/types'
import EChart from '../../components/EChart.vue'

const ACTIVITY = [
  { key: 'stock_in', label: '入库' },
  { key: 'assigned', label: '配备签收' },
  { key: 'loaned', label: '借用签收' },
  { key: 'returned', label: '归还验收' },
] as const
const PAGE_SIZE = 20

const ov = ref<Overview>()
const trend = ref<TrendPoint[]>([])
const months = ref(12)
const activityView = ref<'chart' | 'table'>('chart')
const pct = (v: number) => `${(v * 100).toFixed(1)}%`

async function loadTrend() { trend.value = await api.trend(months.value) }
onMounted(async () => {
  ;[ov.value] = await Promise.all([api.overview(), loadTrend(), searchTx(1), loadPeople()])
})

const kpis = computed(() => {
  const o = ov.value!
  const s = o.by_status
  const usable = o.total - s.scrapped
  return [
    { label: '设备总数', value: usable, sub: s.scrapped ? `另有 ${s.scrapped} 台已报废` : '' },
    { label: '使用率', value: pct(o.utilization), sub: '' },
    { label: '长期配备', value: s.assigned, sub: '' },
    { label: '临时借出', value: s.loaned + s.loan_pending + s.loan_returning, sub: `本月借出 ${o.loans_this_month} 台次` },
    { label: '在库可分配', value: s.in_stock, sub: '' },
    { label: '闲置预警', value: o.idle_levels.slice(1).reduce((a, b) => a + b, 0), sub: `建议回收 ${o.idle_levels[4] ?? 0} 台` },
  ]
})

// 使用率：单系列折线，纵轴 0–100%
const utilOption = computed(() => ({
  grid: { left: 44, right: 16, top: 16, bottom: 28 },
  tooltip: {
    ...tooltipCommon, trigger: 'axis', axisPointer: { type: 'line', lineStyle: { color: C.muted } },
    valueFormatter: (v: number | null) => (v == null ? '无设备' : pct(v)),
  },
  xAxis: { type: 'category', data: trend.value.map((p) => p.month), boundaryGap: false, ...axisCommon, splitLine: { show: false } },
  yAxis: { type: 'value', min: 0, max: 1, ...axisCommon, axisLabel: { ...axisCommon.axisLabel, formatter: (v: number) => `${v * 100}%` } },
  series: [{
    name: '使用率', type: 'line', data: trend.value.map((p) => p.utilization), connectNulls: false,
    lineStyle: { width: 2, color: C.series[0] }, itemStyle: { color: C.series[0] },
    symbol: 'circle', symbolSize: 8, showSymbol: trend.value.length <= 12,
  }],
}))

// 月度流转：4 个系列分组柱，固定色序 + 图例
const activityOption = computed(() => ({
  grid: { left: 36, right: 16, top: 36, bottom: 28 },
  legend: { top: 0, left: 0, itemWidth: 10, itemHeight: 10, icon: 'roundRect', textStyle: { color: C.textSecondary } },
  tooltip: { ...tooltipCommon, trigger: 'axis', axisPointer: { type: 'shadow', shadowStyle: { color: 'rgba(0,0,0,0.04)' } } },
  xAxis: { type: 'category', data: trend.value.map((p) => p.month), ...axisCommon, splitLine: { show: false } },
  yAxis: { type: 'value', minInterval: 1, ...axisCommon },
  series: ACTIVITY.map((s, i) => ({
    name: s.label, type: 'bar', data: trend.value.map((p) => p[s.key]),
    barMaxWidth: 10, barGap: '20%',
    itemStyle: { color: C.series[i], borderRadius: [4, 4, 0, 0], borderColor: C.surface, borderWidth: 1 },
  })),
}))

// 横向单系列柱：长度表示数量，柱尾直接标数值
function hbar(labels: string[], values: number[]) {
  return {
    grid: { left: 8, right: 40, top: 8, bottom: 8, containLabel: true },
    tooltip: { ...tooltipCommon, trigger: 'item', formatter: (p: { name: string; value: number }) => `${p.name}：${p.value} 台` },
    xAxis: { type: 'value', minInterval: 1, ...axisCommon, axisLabel: { show: false } },
    yAxis: { type: 'category', data: labels, inverse: true, ...axisCommon, axisLabel: { color: C.textSecondary, fontSize: 12 } },
    series: [{
      type: 'bar', data: values, barMaxWidth: 16,
      itemStyle: { color: C.series[0], borderRadius: [0, 4, 4, 0] },
      label: { show: true, position: 'right', color: C.text, fontSize: 12 },
    }],
  }
}
const statusRows = computed(() =>
  Object.entries(ov.value!.by_status).filter(([, n]) => n > 0).sort((a, b) => b[1] - a[1]),
)
const statusOption = computed(() => hbar(statusRows.value.map(([k]) => STATUS_LABEL[k]), statusRows.value.map(([, n]) => n)))
const deptOption = computed(() => hbar(ov.value!.by_department.map((d) => d.department), ov.value!.by_department.map((d) => d.count)))

// 流转记录
const people = ref<EmployeeAdmin[]>([])
async function loadPeople() { people.value = await api.manageEmployees({ include_inactive: true }) }
const tx = reactive<TxFilter>({})
const txRange = ref<[string, string] | null>(null)
const txItems = ref<TxRecord[]>([])
const txTotal = ref(0)
const txPage = ref(1)
const txLoading = ref(false)
const txFilter = (): TxFilter => ({
  employee_id: tx.employee_id || undefined, q: tx.q || undefined, action: tx.action || undefined,
  date_from: txRange.value?.[0], date_to: txRange.value?.[1],
})
async function searchTx(page: number) {
  txPage.value = page
  txLoading.value = true
  try {
    const r = await api.txSearch(txFilter(), page, PAGE_SIZE)
    txItems.value = r.items
    txTotal.value = r.total
  } finally { txLoading.value = false }
}
const stamp = () => new Date().toISOString().slice(0, 10).replace(/-/g, '')
async function exportTx() { saveBlob(await api.exportTransactions(txFilter()), `transactions-${stamp()}.xlsx`) }
async function exportDevices() { saveBlob(await api.exportDevices(), `devices-${stamp()}.xlsx`) }
</script>

<style scoped>
.stats { display: flex; flex-direction: column; gap: 16px; }
.head { display: flex; justify-content: space-between; align-items: center; }
.kpis { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 12px; }
.kpi { background: #fff; border: 1px solid #ebeef5; border-radius: 6px; padding: 14px 16px; }
.kpi-value { font-size: 26px; font-weight: 600; color: #303133; font-variant-numeric: tabular-nums; }
.kpi-label { color: #606266; font-size: 13px; margin-top: 2px; }
.kpi-sub { color: #909399; font-size: 12px; margin-top: 4px; }
.row { display: grid; grid-template-columns: repeat(auto-fit, minmax(420px, 1fr)); gap: 16px; }
.card-head { display: flex; justify-content: space-between; align-items: center; }
.hint, .muted { color: #909399; font-size: 12px; }
.meter { display: inline-block; width: 80px; height: 6px; background: #ebeef5; border-radius: 3px; vertical-align: middle; overflow: hidden; }
.meter-fill { height: 100%; background: #257de0; border-radius: 3px; }
.meter-text { margin-left: 8px; font-variant-numeric: tabular-nums; }
.filters { display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 12px; }
.pager { margin-top: 12px; justify-content: flex-end; }
</style>
