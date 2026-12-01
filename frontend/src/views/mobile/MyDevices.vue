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
      <div class="actions">
        <el-button size="small" @click="showHistory(d)">记录</el-button>
        <el-button v-if="d.status === 'pending_sign'" size="small" type="primary" @click="sign(d)">确认签收</el-button>
        <el-button v-if="d.status === 'assigned'" size="small" @click="giveBack(d)">归还设备</el-button>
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
import { STATUS_LABEL, STATUS_TAG, type Device, type Transaction } from '../../api/types'
import HistoryTimeline from '../../components/HistoryTimeline.vue'

const list = ref<Device[]>([])
const loaded = ref(false)
async function load() { list.value = await api.myDevices(); loaded.value = true }
onMounted(load)

async function sign(d: Device) {
  await ElMessageBox.confirm(
    `请核对实物：${d.brand} ${d.model}，SN ${d.sn}${d.accessories ? `，配件：${d.accessories}` : ''}。确认签收后由你承担保管责任。`,
    '确认签收', { confirmButtonText: '确认签收' },
  )
  await api.sign(d.id); ElMessage.success('签收成功'); load()
}

async function giveBack(d: Device) {
  const { value } = await ElMessageBox.prompt('归还原因（可选）', `归还 ${d.code}`, { confirmButtonText: '提交归还' })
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
.actions { margin-top: 10px; display: flex; justify-content: flex-end; }
</style>
