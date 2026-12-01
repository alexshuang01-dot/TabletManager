<template>
  <div>
    <div class="toolbar">
      <el-select v-model="filter.status" placeholder="全部状态" clearable style="width: 140px" @change="load">
        <el-option v-for="(l, k) in STATUS_LABEL" :key="k" :label="l" :value="k" />
      </el-select>
      <el-input v-model="filter.q" placeholder="编号 / SN / 型号" clearable style="width: 220px" @change="load" />
      <el-button type="primary" @click="openForm()">采购入库</el-button>
      <el-button @click="importVisible = true">Excel 批量导入</el-button>
    </div>

    <el-table :data="list" v-loading="loading" border :row-class-name="rowClass">
      <el-table-column label="设备编号" width="160">
        <template #default="{ row }"><el-button link type="primary" @click="openDetail(row)">{{ row.code }}</el-button></template>
      </el-table-column>
      <el-table-column label="品牌型号" min-width="160">
        <template #default="{ row }">{{ row.brand }} {{ row.model }} <span class="muted">{{ row.storage }} {{ row.color }}</span></template>
      </el-table-column>
      <el-table-column prop="sn" label="SN" width="160" />
      <el-table-column label="状态" width="110">
        <template #default="{ row }"><el-tag :type="STATUS_TAG[row.status]">{{ STATUS_LABEL[row.status] }}</el-tag></template>
      </el-table-column>
      <el-table-column label="持有人" width="90">
        <template #default="{ row }">{{ row.holder?.name || '-' }}</template>
      </el-table-column>
      <el-table-column label="长期配备人" width="100">
        <template #default="{ row }">{{ row.owner?.name || '-' }}</template>
      </el-table-column>
      <el-table-column label="操作" width="200" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click="openDetail(row)">详情</el-button>
          <el-button v-if="row.status === 'in_stock'" link type="primary" @click="openAssign(row)">分配</el-button>
          <el-button v-if="row.status === 'pending_sign'" link type="warning" @click="cancelAssign(row)">撤销分配</el-button>
          <el-button v-if="row.status === 'assigned'" link type="danger" @click="recall(row)">发起回收</el-button>
          <el-button v-if="row.status === 'returning'" link type="success" @click="accept(row)">验收入库</el-button>
          <el-button v-if="row.status === 'loan_pending'" link type="warning" @click="cancelLoan(row)">撤销借出</el-button>
          <el-button v-if="['loaned', 'loan_returning'].includes(row.status)" link type="success" @click="acceptLoan(row)">借用验收</el-button>
        </template>
      </el-table-column>
    </el-table>

    <!-- 入库 / 编辑 -->
    <el-dialog v-model="formVisible" :title="editing ? `编辑 ${editing.code}` : '采购入库'" width="520px">
      <el-form ref="formRef" :model="form" :rules="rules" label-width="90px">
        <el-form-item label="品牌" prop="brand"><el-input v-model="form.brand" /></el-form-item>
        <el-form-item label="型号" prop="model"><el-input v-model="form.model" /></el-form-item>
        <el-form-item label="SN" prop="sn"><el-input v-model="form.sn" /></el-form-item>
        <el-form-item label="IMEI"><el-input v-model="form.imei" placeholder="WiFi 版可不填" /></el-form-item>
        <el-form-item label="颜色"><el-input v-model="form.color" /></el-form-item>
        <el-form-item label="存储容量"><el-input v-model="form.storage" placeholder="如 128GB" /></el-form-item>
        <el-form-item label="采购日期"><el-date-picker v-model="form.purchase_date" value-format="YYYY-MM-DD" /></el-form-item>
        <el-form-item label="采购价格"><el-input-number v-model="form.purchase_price" :min="0" :precision="2" /></el-form-item>
        <el-form-item label="配件清单"><el-input v-model="form.accessories" type="textarea" /></el-form-item>
        <el-form-item label="备注"><el-input v-model="form.remark" type="textarea" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="formVisible = false">取消</el-button>
        <el-button type="primary" @click="submitForm">{{ editing ? '保存' : '入库' }}</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="assignVisible" title="分配设备" width="400px">
      <p>设备：{{ current?.code }} {{ current?.model }}</p>
      <el-select v-model="assignTo" placeholder="选择销售" style="width: 100%">
        <el-option v-for="e in sales" :key="e.id" :label="`${e.name}（${e.department || ''}）`" :value="e.id" />
      </el-select>
      <template #footer>
        <el-button @click="assignVisible = false">取消</el-button>
        <el-button type="primary" :disabled="!assignTo" @click="submitAssign">确认分配</el-button>
      </template>
    </el-dialog>

    <!-- 详情 -->
    <el-drawer v-model="detailVisible" :title="current ? `${current.code} · ${current.brand} ${current.model}` : ''" size="560px">
      <template v-if="current">
        <el-tabs v-model="detailTab">
          <el-tab-pane label="基本信息" name="info">
            <el-descriptions :column="2" border size="small">
              <el-descriptions-item label="状态">
                <el-tag :type="STATUS_TAG[current.status]" size="small">{{ STATUS_LABEL[current.status] }}</el-tag>
              </el-descriptions-item>
              <el-descriptions-item label="持有人">{{ current.holder?.name || '-' }}</el-descriptions-item>
              <el-descriptions-item label="长期配备人">{{ current.owner?.name || '-' }}</el-descriptions-item>
              <el-descriptions-item label="入库时间">{{ fmtTime(current.created_at).slice(0, 10) }}</el-descriptions-item>
              <el-descriptions-item label="SN">{{ current.sn }}</el-descriptions-item>
              <el-descriptions-item label="IMEI">{{ current.imei || '-' }}</el-descriptions-item>
              <el-descriptions-item label="颜色">{{ current.color || '-' }}</el-descriptions-item>
              <el-descriptions-item label="存储容量">{{ current.storage || '-' }}</el-descriptions-item>
              <el-descriptions-item label="采购日期">{{ current.purchase_date || '-' }}</el-descriptions-item>
              <el-descriptions-item label="采购价格">{{ current.purchase_price ? `¥${current.purchase_price}` : '-' }}</el-descriptions-item>
              <el-descriptions-item label="配件清单" :span="2">{{ current.accessories || '-' }}</el-descriptions-item>
              <el-descriptions-item label="备注" :span="2">{{ current.remark || '-' }}</el-descriptions-item>
            </el-descriptions>
            <div class="detail-actions">
              <el-button v-if="current.status !== 'scrapped'" @click="openForm(current)">编辑信息</el-button>
              <el-button v-if="current.status === 'in_stock'" type="danger" plain @click="scrap(current)">报废</el-button>
            </div>
          </el-tab-pane>
          <el-tab-pane label="照片" name="photos">
            <DevicePhotos v-if="detailTab === 'photos'" :device-id="current.id" :editable="current.status !== 'scrapped'" />
          </el-tab-pane>
          <el-tab-pane label="流转记录" name="history">
            <HistoryTimeline :items="history" />
          </el-tab-pane>
        </el-tabs>
      </template>
    </el-drawer>

    <ImportDialog v-model="importVisible" @imported="load" />
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage, ElMessageBox, type FormInstance } from 'element-plus'
import { api, fmtTime } from '../../api'
import { STATUS_LABEL, STATUS_TAG, type Device, type Employee, type Transaction } from '../../api/types'
import DevicePhotos from '../../components/DevicePhotos.vue'
import HistoryTimeline from '../../components/HistoryTimeline.vue'
import ImportDialog from '../../components/ImportDialog.vue'

const route = useRoute()
const list = ref<Device[]>([])
const loading = ref(false)
const filter = reactive({ status: (route.query.status as string) || '', q: '' })
const rowClass = ({ row }: { row: Device }) => (row.status === 'scrapped' ? 'scrapped' : '')

async function load() {
  loading.value = true
  try { list.value = await api.devices({ status: filter.status || undefined, q: filter.q || undefined }) }
  finally { loading.value = false }
}
onMounted(load)

async function refreshCurrent() {
  await load()
  if (current.value) {
    current.value = list.value.find((d) => d.id === current.value!.id) ?? current.value
    if (detailVisible.value) history.value = await api.deviceHistory(current.value.id)
  }
}

// 入库 / 编辑
const formVisible = ref(false)
const formRef = ref<FormInstance>()
const editing = ref<Device | null>(null)
type Form = {
  brand: string; model: string; sn: string; imei: string | null; color: string | null; storage: string | null
  purchase_date: string | null; purchase_price: number | undefined; accessories: string | null; remark: string | null
}
const emptyForm = (): Form => ({
  brand: '', model: '', sn: '', imei: '', color: '', storage: '', purchase_date: '',
  purchase_price: undefined, accessories: '', remark: '',
})
const form = ref<Form>(emptyForm())
const rules = { brand: [{ required: true, message: '必填' }], model: [{ required: true, message: '必填' }], sn: [{ required: true, message: '必填' }] }
function openForm(d?: Device) {
  editing.value = d ?? null
  form.value = d
    ? {
        brand: d.brand, model: d.model, sn: d.sn, imei: d.imei, color: d.color, storage: d.storage,
        purchase_date: d.purchase_date, purchase_price: d.purchase_price ? Number(d.purchase_price) : undefined,
        accessories: d.accessories, remark: d.remark,
      }
    : emptyForm()
  formVisible.value = true
}
async function submitForm() {
  await formRef.value?.validate()
  // 空字符串转成 null，避免唯一约束把多个空 IMEI 当成重复
  const body = Object.fromEntries(Object.entries(form.value).map(([k, v]) => [k, v === '' || v === undefined ? null : v]))
  if (editing.value) {
    await api.updateDevice(editing.value.id, body as Partial<Device>)
    ElMessage.success('已保存')
  } else {
    const d = await api.createDevice(body as Partial<Device>)
    ElMessage.success(`入库成功，编号 ${d.code}`)
  }
  formVisible.value = false
  refreshCurrent()
}

// 分配
const current = ref<Device>()
const assignVisible = ref(false)
const assignTo = ref<number>()
const sales = ref<Employee[]>([])
async function openAssign(d: Device) {
  current.value = d; assignTo.value = undefined
  sales.value = await api.employees('sales')
  assignVisible.value = true
}
async function submitAssign() {
  await api.assign(current.value!.id, assignTo.value!)
  ElMessage.success('已分配，等待销售签收')
  assignVisible.value = false
  load()
}

async function cancelAssign(d: Device) {
  await ElMessageBox.confirm(`撤销 ${d.code} 的分配？`, '确认')
  await api.cancelAssign(d.id); load()
}
async function recall(d: Device) {
  const { value } = await ElMessageBox.prompt(`回收 ${d.holder?.name} 持有的 ${d.code}，请填写回收原因`, '发起回收', {
    inputValidator: (v) => !!v?.trim() || '请填写原因',
  })
  await api.recall(d.id, value); ElMessage.success('已发起回收，待设备交回后验收'); load()
}
async function accept(d: Device) {
  await ElMessageBox.confirm(`确认 ${d.code} 已交回且验收合格（配件齐全）？`, '验收入库')
  await api.acceptReturn(d.id); ElMessage.success('已入库'); load()
}
async function cancelLoan(d: Device) {
  await ElMessageBox.confirm(`撤销 ${d.code} 的借出？设备将回到${d.owner?.name || '库存'}。`, '确认')
  await api.cancelLoan(d.id); load()
}
async function acceptLoan(d: Device) {
  await ElMessageBox.confirm(`确认 ${d.code} 已交回且验收合格？设备将回到${d.owner?.name ? `「${d.owner.name}」的长期配备` : '库存'}。`, '借用验收')
  await api.acceptLoan(d.id); ElMessage.success('已验收'); load()
}
async function scrap(d: Device) {
  const { value } = await ElMessageBox.prompt(
    `报废后设备不能再分配或借出，且不可撤销。请填写报废原因：`, `报废 ${d.code}`,
    { confirmButtonText: '确认报废', confirmButtonClass: 'el-button--danger', inputValidator: (v) => !!v?.trim() || '请填写原因' },
  )
  await api.scrap(d.id, value.trim())
  ElMessage.success('已报废')
  refreshCurrent()
}

// 详情
const detailVisible = ref(false)
const detailTab = ref('info')
const history = ref<Transaction[]>([])
async function openDetail(d: Device) {
  current.value = d
  detailTab.value = 'info'
  history.value = await api.deviceHistory(d.id)
  detailVisible.value = true
}

const importVisible = ref(false)
</script>

<style scoped>
.toolbar { display: flex; gap: 8px; margin-bottom: 12px; flex-wrap: wrap; }
.muted { color: #909399; font-size: 12px; }
.detail-actions { margin-top: 16px; display: flex; gap: 8px; }
:deep(.scrapped) { color: #c0c4cc; }
</style>
