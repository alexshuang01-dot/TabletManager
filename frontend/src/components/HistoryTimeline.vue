<template>
  <el-empty v-if="!items.length" description="暂无记录" />
  <el-timeline v-else>
    <el-timeline-item v-for="t in items" :key="t.id" :timestamp="fmtTime(t.created_at)" placement="top">
      <b>{{ ACTION_LABEL[t.action] || t.action }}</b>
      <span class="sub">
        {{ STATUS_LABEL[t.from_status || ''] || '—' }} → {{ STATUS_LABEL[t.to_status] }}
      </span>
      <div class="sub">
        持有人：{{ t.from_holder?.name || '库房' }} → {{ t.to_holder?.name || '库房' }}
        · 操作人：{{ t.operator.name }}
      </div>
      <div v-if="t.reason" class="sub">原因：{{ t.reason }}</div>
    </el-timeline-item>
  </el-timeline>
</template>

<script setup lang="ts">
import { fmtTime } from '../api'
import { ACTION_LABEL, STATUS_LABEL, type Transaction } from '../api/types'

defineProps<{ items: Transaction[] }>()
</script>

<style scoped>
.sub { color: #606266; font-size: 13px; margin-left: 8px; }
div.sub { margin-left: 0; margin-top: 2px; }
</style>
