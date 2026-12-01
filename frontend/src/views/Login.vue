<template>
  <div class="login">
    <el-card class="box">
      <h2>平板资产管理</h2>
      <p class="tip">开发登录：选择一个员工身份进入（接入钉钉后改为免登）</p>
      <div v-for="u in users" :key="u.id" class="user" @click="login(u)">
        <div>
          <b>{{ u.name }}</b>
          <span class="dept">{{ u.department }}</span>
        </div>
        <el-tag :type="u.role === 'admin' ? 'danger' : 'primary'" size="small">
          {{ u.role === 'admin' ? '管理员 · Web后台' : '销售 · 钉钉H5' }}
        </el-tag>
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '../api'
import { auth } from '../api/client'
import type { Employee } from '../api/types'

const router = useRouter()
const users = ref<Employee[]>([])

onMounted(async () => { users.value = await api.devUsers() })

async function login(u: Employee) {
  const res = await api.devLogin(u.id)
  auth.save(res.access_token, res.user)
  router.push(res.user.role === 'admin' ? '/admin' : '/m')
}
</script>

<style scoped>
.login { min-height: 100%; display: flex; align-items: center; justify-content: center; padding: 16px; box-sizing: border-box; }
.box { width: 100%; max-width: 420px; }
h2 { margin: 0 0 4px; }
.tip { color: #909399; font-size: 13px; margin: 0 0 16px; }
.user { display: flex; justify-content: space-between; align-items: center; padding: 12px; border: 1px solid #ebeef5; border-radius: 6px; margin-bottom: 8px; cursor: pointer; }
.user:hover { border-color: #409eff; background: #ecf5ff; }
.dept { color: #909399; font-size: 12px; margin-left: 8px; }
</style>
