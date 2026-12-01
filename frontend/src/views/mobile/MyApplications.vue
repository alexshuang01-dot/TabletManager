<template>
  <div>
    <el-empty v-if="loaded && !list.length" description="暂无申请记录" />
    <div v-for="a in list" :key="a.id" class="card">
      <div class="row">
        <b>长期配备申请 #{{ a.id }}</b>
        <el-tag size="small" :type="tag[a.status]">{{ APP_STATUS_LABEL[a.status] }}</el-tag>
      </div>
      <div class="meta">{{ a.reason }}</div>
      <div class="meta">提交于 {{ fmtTime(a.created_at) }}</div>
      <div v-if="a.device" class="meta">分配设备：{{ a.device.code }} {{ a.device.model }}（请到「我的设备」签收）</div>
      <div v-if="a.approve_comment" class="meta">审批意见：{{ a.approve_comment }}</div>
      <div v-if="a.status === 'pending'" class="actions">
        <el-button size="small" @click="cancel(a)">撤回</el-button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { api, fmtTime } from '../../api'
import { APP_STATUS_LABEL, type Application } from '../../api/types'

const tag: Record<string, 'warning' | 'success' | 'danger' | 'info'> = { pending: 'warning', approved: 'success', rejected: 'danger', cancelled: 'info' }
const list = ref<Application[]>([])
const loaded = ref(false)
async function load() { list.value = await api.myApplications(); loaded.value = true }
onMounted(load)
async function cancel(a: Application) { await api.cancelApplication(a.id); load() }
</script>

<style scoped>
.card { background: #fff; border-radius: 8px; padding: 14px; margin-bottom: 12px; }
.row { display: flex; justify-content: space-between; align-items: center; }
.meta { color: #606266; font-size: 13px; margin-top: 6px; }
.actions { margin-top: 10px; text-align: right; }
</style>
