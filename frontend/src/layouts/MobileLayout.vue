<template>
  <div class="m">
    <header class="top">
      <span>{{ route.meta.title }}</span>
      <a class="logout" @click="logout">{{ auth.user?.name }} · 退出</a>
    </header>
    <main class="body"><router-view /></main>
    <nav class="tabbar">
      <router-link to="/m/devices">我的设备</router-link>
      <router-link to="/m/apply">申请配备</router-link>
      <router-link to="/m/loan">活动借用</router-link>
      <router-link to="/m/applications">我的申请</router-link>
    </nav>
  </div>
</template>

<script setup lang="ts">
import { useRoute, useRouter } from 'vue-router'
import { auth } from '../api/client'

const route = useRoute()
const router = useRouter()
function logout() { auth.clear(); router.push('/login') }
</script>

<style scoped>
.m { max-width: 600px; margin: 0 auto; min-height: 100%; display: flex; flex-direction: column; }
.top { position: sticky; top: 0; z-index: 10; background: #fff; padding: 12px 16px; display: flex; justify-content: space-between; font-weight: 600; border-bottom: 1px solid #ebeef5; }
.logout { font-weight: normal; font-size: 13px; color: #909399; cursor: pointer; }
.body { flex: 1; padding: 12px 16px 72px; }
.tabbar { position: fixed; bottom: 0; left: 0; right: 0; height: 56px; display: flex; background: #fff; border-top: 1px solid #ebeef5; }
.tabbar a { flex: 1; display: flex; align-items: center; justify-content: center; color: #606266; text-decoration: none; font-size: 14px; }
.tabbar a.router-link-active { color: #409eff; font-weight: 600; }
</style>
