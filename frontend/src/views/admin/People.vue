<template>
  <div>
    <div class="toolbar">
      <el-input v-model="filter.q" placeholder="姓名 / 部门 / 手机" clearable style="width: 200px" @change="load" />
      <el-select v-model="filter.role" placeholder="全部角色" clearable style="width: 120px" @change="load">
        <el-option label="销售" value="sales" />
        <el-option label="管理员" value="admin" />
      </el-select>
      <el-checkbox v-model="filter.include_inactive" @change="load">显示已停用</el-checkbox>
      <el-button type="primary" @click="openForm()">新增员工</el-button>
    </div>

    <el-table :data="list" border :row-class-name="rowClass">
      <el-table-column prop="name" label="姓名" width="100" />
      <el-table-column prop="department" label="部门" min-width="120" />
      <el-table-column label="角色" width="90">
        <template #default="{ row }">
          <el-tag :type="row.role === 'admin' ? 'danger' : 'primary'" size="small">{{ row.role === 'admin' ? '管理员' : '销售' }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="mobile" label="手机" width="130" />
      <el-table-column prop="dingtalk_userid" label="钉钉 UserID" width="130" />
      <el-table-column label="设备" width="110">
        <template #default="{ row }">
          <el-button v-if="row.owned_count || row.held_count" link type="primary" @click="showHoldings(row)">
            配备 {{ row.owned_count }} / 持有 {{ row.held_count }}
          </el-button>
          <span v-else class="muted">无</span>
        </template>
      </el-table-column>
      <el-table-column label="状态" width="150">
        <template #default="{ row }">
          <span v-if="row.active">在职</span>
          <span v-else class="muted">已停用 {{ row.deactivated_at ? fmtTime(row.deactivated_at).slice(0, 10) : '' }}</span>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="140" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click="openForm(row)">编辑</el-button>
          <el-button v-if="row.active" link type="danger" :disabled="row.id === me" @click="openDeactivate(row)">停用</el-button>
          <el-button v-else link type="success" @click="activate(row)">启用</el-button>
        </template>
      </el-table-column>
    </el-table>

    <!-- 新增 / 编辑 -->
    <el-dialog v-model="formVisible" :title="editing ? `编辑 ${editing.name}` : '新增员工'" width="440px">
      <el-form ref="formRef" :model="form" :rules="rules" label-width="100px">
        <el-form-item label="姓名" prop="name"><el-input v-model="form.name" maxlength="64" /></el-form-item>
        <el-form-item label="部门"><el-input v-model="form.department" maxlength="128" /></el-form-item>
        <el-form-item label="手机"><el-input v-model="form.mobile" maxlength="32" /></el-form-item>
        <el-form-item label="角色">
          <el-radio-group v-model="form.role" :disabled="editing?.id === me">
            <el-radio value="sales">销售</el-radio>
            <el-radio value="admin">管理员</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="钉钉 UserID">
          <el-input v-model="form.dingtalk_userid" placeholder="接入钉钉后自动同步，可先不填" maxlength="64" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="formVisible = false">取消</el-button>
        <el-button type="primary" @click="submitForm">保存</el-button>
      </template>
    </el-dialog>

    <!-- 持有设备 -->
    <el-drawer v-model="holdingsVisible" :title="`${current?.name} 名下设备`" size="480px">
      <HoldingsList v-if="holdings" :holdings="holdings" :employee-id="current!.id" />
    </el-drawer>

    <!-- 停用 -->
    <el-dialog v-model="deactivateVisible" :title="`停用 ${current?.name}`" width="560px">
      <template v-if="holdings">
        <p>停用后该员工将无法登录，也不能再被分配设备。</p>
        <HoldingsList :holdings="holdings" :employee-id="current!.id" />
        <el-checkbox v-if="ownedAssigned > 0" v-model="recallOwned" style="margin-top: 12px">
          同时对其 {{ ownedAssigned }} 台长期配备设备发起回收
        </el-checkbox>
        <ul class="muted rules">
          <li>待审批的申请、未签收的分配和借出会自动撤销</li>
          <li>借用中、归还中的设备需线下收回后验收</li>
          <li>他的设备如果正借给别人，借用结束验收后会直接回到库存</li>
        </ul>
        <el-input v-model="reason" placeholder="停用原因（如：离职）" maxlength="200" />
      </template>
      <template #footer>
        <el-button @click="deactivateVisible = false">取消</el-button>
        <el-button type="danger" @click="submitDeactivate">确认停用</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, h, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance } from 'element-plus'
import { api, fmtTime } from '../../api'
import { auth } from '../../api/client'
import type { EmployeeAdmin, EmployeeForm, Holdings, OffboardResult } from '../../api/types'
import HoldingsList from '../../components/HoldingsList.vue'

const me = auth.user?.id
const rowClass = ({ row }: { row: EmployeeAdmin }) => (row.active ? '' : 'inactive')
const filter = reactive({ q: '', role: '', include_inactive: false })
const list = ref<EmployeeAdmin[]>([])
async function load() {
  list.value = await api.manageEmployees({
    q: filter.q || undefined, role: filter.role || undefined, include_inactive: filter.include_inactive,
  })
}
onMounted(load)

// 新增 / 编辑
const formVisible = ref(false)
const formRef = ref<FormInstance>()
const editing = ref<EmployeeAdmin | null>(null)
const form = ref<EmployeeForm>({ name: '', department: '', mobile: '', role: 'sales', dingtalk_userid: '' })
const rules = { name: [{ required: true, message: '请填写姓名' }] }
function openForm(e?: EmployeeAdmin) {
  editing.value = e ?? null
  form.value = e
    ? { name: e.name, department: e.department, mobile: e.mobile, role: e.role, dingtalk_userid: e.dingtalk_userid }
    : { name: '', department: '', mobile: '', role: 'sales', dingtalk_userid: '' }
  formVisible.value = true
}
async function submitForm() {
  await formRef.value?.validate()
  if (editing.value) await api.updateEmployee(editing.value.id, form.value)
  else await api.createEmployee(form.value)
  ElMessage.success('已保存')
  formVisible.value = false
  load()
}

// 持有设备
const current = ref<EmployeeAdmin>()
const holdings = ref<Holdings>()
const holdingsVisible = ref(false)
async function showHoldings(e: EmployeeAdmin) {
  current.value = e
  holdings.value = await api.holdings(e.id)
  holdingsVisible.value = true
}

// 停用
const deactivateVisible = ref(false)
const recallOwned = ref(true)
const reason = ref('')
const ownedAssigned = computed(
  () => holdings.value?.devices.filter((d) => d.status === 'assigned' && d.owner?.id === current.value?.id).length ?? 0,
)
async function openDeactivate(e: EmployeeAdmin) {
  current.value = e
  recallOwned.value = true
  reason.value = ''
  holdings.value = await api.holdings(e.id)
  deactivateVisible.value = true
}
async function submitDeactivate() {
  const res = await api.deactivate(current.value!.id, { recall_owned: recallOwned.value, reason: reason.value || undefined })
  deactivateVisible.value = false
  load()
  showResult(res)
}
function showResult(r: OffboardResult) {
  const lines: string[] = []
  if (r.recalled.length) lines.push(`已发起回收：${r.recalled.join('、')}（设备交回后在设备档案中验收入库）`)
  if (r.cancelled_assign.length) lines.push(`已撤销未签收的分配：${r.cancelled_assign.join('、')}`)
  if (r.cancelled_loans.length) lines.push(`已撤销未签收的借出：${r.cancelled_loans.join('、')}`)
  if (r.cancelled_requests) lines.push(`已撤销待审批申请 ${r.cancelled_requests} 条`)
  r.follow_up.forEach((f) => lines.push(`⚠ 需跟进 ${f.code}：${f.note}`))
  if (!lines.length) lines.push('该员工名下没有设备和待处理申请')
  ElMessageBox.alert(h('div', lines.map((l) => h('p', { style: 'margin: 4px 0' }, l))), `${current.value?.name} 已停用`)
}

async function activate(e: EmployeeAdmin) {
  await ElMessageBox.confirm(`重新启用 ${e.name}？`, '确认')
  await api.activate(e.id)
  ElMessage.success('已启用')
  load()
}
</script>

<style scoped>
.toolbar { display: flex; gap: 12px; align-items: center; margin-bottom: 12px; flex-wrap: wrap; }
.muted { color: #909399; font-size: 12px; }
.rules { padding-left: 18px; margin: 12px 0; line-height: 1.8; }
:deep(.inactive) { color: #c0c4cc; }
</style>
