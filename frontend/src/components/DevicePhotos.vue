<template>
  <div>
    <div class="grid">
      <div v-for="p in items" :key="p.id" class="cell">
        <el-image :src="urls[p.id]" :preview-src-list="previewList" :initial-index="previewIndex(p.id)" fit="cover" class="img" />
        <el-button v-if="editable" class="del" circle size="small" type="danger" :icon="Delete" @click="remove(p)" />
      </div>
      <label v-if="editable && items.length < 10" class="cell add">
        <input type="file" accept="image/jpeg,image/png,image/webp" multiple hidden @change="onPick" />
        <span v-if="uploading">上传中…</span>
        <span v-else>＋ 上传照片</span>
      </label>
    </div>
    <p v-if="!items.length && !editable" class="muted">暂无照片</p>
    <p v-if="editable" class="muted">支持 JPG / PNG / WebP，单张不超过 5MB，最多 10 张</p>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Delete } from '@element-plus/icons-vue'
import { api } from '../api'
import type { Photo } from '../api/types'

const props = defineProps<{ deviceId: number; editable?: boolean }>()
const items = ref<Photo[]>([])
const urls = ref<Record<number, string>>({})
const uploading = ref(false)

const previewList = computed(() => items.value.map((p) => urls.value[p.id]).filter(Boolean))
const previewIndex = (id: number) => items.value.findIndex((p) => p.id === id)

function revokeAll() {
  Object.values(urls.value).forEach((u) => URL.revokeObjectURL(u))
  urls.value = {}
}

// 图片接口需要登录凭证，<img src> 带不上请求头，所以先取 blob 再生成本地地址
async function load() {
  revokeAll()
  items.value = await api.photos(props.deviceId)
  for (const p of items.value) {
    api.photoBlob(p.id).then((b) => { urls.value = { ...urls.value, [p.id]: URL.createObjectURL(b) } })
  }
}
watch(() => props.deviceId, load, { immediate: true })
onBeforeUnmount(revokeAll)

async function onPick(e: Event) {
  const input = e.target as HTMLInputElement
  const files = Array.from(input.files || [])
  input.value = ''
  uploading.value = true
  try {
    for (const f of files) {
      if (f.size > 5 * 1024 * 1024) { ElMessage.warning(`${f.name} 超过 5MB，已跳过`); continue }
      await api.uploadPhoto(props.deviceId, f)
    }
  } finally {
    uploading.value = false
    load()
  }
}

async function remove(p: Photo) {
  await ElMessageBox.confirm('删除这张照片？', '确认')
  await api.deletePhoto(p.id)
  load()
}
</script>

<style scoped>
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(110px, 1fr)); gap: 10px; }
.cell { position: relative; aspect-ratio: 1; border-radius: 6px; overflow: hidden; background: #f5f7fa; }
.img { width: 100%; height: 100%; }
.del { position: absolute; top: 4px; right: 4px; }
.add { display: flex; align-items: center; justify-content: center; border: 1px dashed #dcdfe6; color: #909399; cursor: pointer; font-size: 13px; }
.add:hover { border-color: #409eff; color: #409eff; }
.muted { color: #909399; font-size: 12px; }
</style>
