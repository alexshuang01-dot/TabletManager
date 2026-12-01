<template>
  <el-container class="layout">
    <el-aside width="200px" class="aside">
      <div class="brand">平板资产管理</div>
      <el-menu router :default-active="route.path">
        <el-menu-item index="/admin/dashboard">首页仪表盘</el-menu-item>
        <el-menu-item index="/admin/devices">设备资产档案</el-menu-item>
        <el-menu-item index="/admin/applications">长期配备审批</el-menu-item>
        <el-menu-item index="/admin/loans">临时借用管理</el-menu-item>
        <el-menu-item index="/admin/idle">闲置设备管理</el-menu-item>
        <el-menu-item index="/admin/people">人员管理</el-menu-item>
        <el-menu-item index="/admin/stats">数据统计</el-menu-item>
      </el-menu>
    </el-aside>
    <el-container>
      <el-header class="header">
        <span>{{ route.meta.title }}</span>
        <span>{{ auth.user?.name }} <el-button link type="primary" @click="logout">退出</el-button></span>
      </el-header>
      <el-main><router-view /></el-main>
    </el-container>
  </el-container>
</template>

<script setup lang="ts">
import { useRoute, useRouter } from 'vue-router'
import { auth } from '../api/client'

const route = useRoute()
const router = useRouter()
function logout() { auth.clear(); router.push('/login') }
</script>

<style scoped>
.layout { height: 100%; }
.aside { background: #fff; border-right: 1px solid #ebeef5; }
.brand { height: 60px; line-height: 60px; text-align: center; font-weight: 600; border-bottom: 1px solid #ebeef5; }
.aside .el-menu { border-right: none; }
.header { background: #fff; border-bottom: 1px solid #ebeef5; display: flex; justify-content: space-between; align-items: center; }
</style>
