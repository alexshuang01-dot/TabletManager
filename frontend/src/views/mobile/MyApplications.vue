<template>
  <el-tabs v-model="tab" stretch>
    <el-tab-pane label="活动借用" name="loan">
      <el-empty v-if="loaded && !loanReqs.length" description="暂无借用申请" />
      <div v-for="r in loanReqs" :key="r.id" class="card">
        <div class="row">
          <b>{{ r.activity.name }}</b>
          <el-tag size="small" :type="loanTag[r.status]">{{ LOAN_REQ_STATUS_LABEL[r.status] }}</el-tag>
        </div>
        <div class="meta">活动 {{ r.activity.activity_date }}{{ r.activity.location ? ` · ${r.activity.location}` : '' }}</div>
        <div class="meta">借用 {{ r.start_date }} ~ {{ r.due_date }} · 申请 {{ r.quantity }} 台</div>
        <div v-for="l in r.loans" :key="l.id" class="meta">
          · {{ l.device.code }} {{ l.device.model }}：{{ LOAN_STATUS_LABEL[l.status] }}
          <el-tag v-if="l.overdue" type="danger" size="small">逾期</el-tag>
        </div>
        <div v-if="r.approve_comment" class="meta">审批意见：{{ r.approve_comment }}</div>
        <div v-if="r.status === 'pending'" class="actions">
          <el-button size="small" @click="cancelLoan(r)">撤回</el-button>
        </div>
      </div>
    </el-tab-pane>

    <el-tab-pane label="长期配备" name="assign">
      <el-empty v-if="loaded && !list.length" description="暂无申请记录" />
      <div v-for="a in list" :key="a.id" class="card">
        <div class="row">
          <b>长期配备申请 #{{ a.id }}</b>
          <el-tag size="small" :type="tag[a.status]">{{ APP_STATUS_LABEL[a.status] }}</el-tag>
        </div>
        <div class="meta">{{ a.reason }}</div>
        <div class="meta">提交于 {{ fmtTime(a.created_at) }}</div>
        <div v-if="a.device" class="meta">分配设备：{{ a.device.code }} {{ a.device.model }}</div>
        <div v-if="a.approve_comment" class="meta">审批意见：{{ a.approve_comment }}</div>
        <div v-if="a.status === 'pending'" class="actions">
          <el-button size="small" @click="cancel(a)">撤回</el-button>
        </div>
      </div>
    </el-tab-pane>
  </el-tabs>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { api, fmtTime } from '../../api'
import {
  APP_STATUS_LABEL, LOAN_REQ_STATUS_LABEL, LOAN_STATUS_LABEL, type Application, type LoanRequest,
} from '../../api/types'

type TagType = 'warning' | 'success' | 'danger' | 'info' | 'primary'
const tag: Record<string, TagType> = { pending: 'warning', approved: 'success', rejected: 'danger', cancelled: 'info' }
const loanTag: Record<string, TagType> = { ...tag, approved: 'primary', completed: 'success' }

const route = useRoute()
const tab = ref((route.query.tab as string) || 'loan')
const list = ref<Application[]>([])
const loanReqs = ref<LoanRequest[]>([])
const loaded = ref(false)
async function load() {
  ;[list.value, loanReqs.value] = await Promise.all([api.myApplications(), api.myLoanRequests()])
  loaded.value = true
}
onMounted(load)
async function cancel(a: Application) { await api.cancelApplication(a.id); load() }
async function cancelLoan(r: LoanRequest) { await api.cancelLoanRequest(r.id); load() }
</script>

<style scoped>
.card { background: #fff; border-radius: 8px; padding: 14px; margin-bottom: 12px; }
.row { display: flex; justify-content: space-between; align-items: center; }
.meta { color: #606266; font-size: 13px; margin-top: 6px; }
.actions { margin-top: 10px; text-align: right; }
</style>
