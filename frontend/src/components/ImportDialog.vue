<template>
  <el-dialog :model-value="modelValue" title="Excel 批量入库" width="600px" @update:model-value="close">
    <el-steps :active="step" finish-status="success" simple style="margin-bottom: 16px">
      <el-step title="下载模板" />
      <el-step title="上传校验" />
      <el-step title="确认导入" />
    </el-steps>

    <p>
      1. <el-button link type="primary" @click="downloadTemplate">下载导入模板</el-button>，按模板填写设备信息
      （品牌、型号、SN 必填，设备编号由系统生成）。
    </p>
    <p>
      2. 选择填好的文件：
      <label class="pick">
        <input type="file" accept=".xlsx" hidden @change="onPick" />
        <el-button size="small" tag="span">{{ file ? '重新选择' : '选择文件' }}</el-button>
      </label>
      <span v-if="file" class="muted">{{ file.name }}</span>
    </p>

    <div v-if="checking" class="muted">正在校验…</div>
    <template v-else-if="result">
      <el-alert v-if="result.errors.length" type="error" :closable="false" show-icon
        :title="`发现 ${result.errors.length} 处问题，整份文件不会导入，请修改后重新选择文件`" />
      <el-table v-if="result.errors.length" :data="result.errors" size="small" max-height="260" style="margin-top: 8px">
        <el-table-column label="行" width="60"><template #default="{ row }">{{ row.row || '-' }}</template></el-table-column>
        <el-table-column prop="field" label="列" width="110" />
        <el-table-column prop="message" label="问题" />
      </el-table>
      <el-alert v-else-if="!created.length" type="success" :closable="false" show-icon
        :title="`校验通过，共 ${result.total} 台设备，确认后将全部入库`" />
      <el-alert v-else type="success" :closable="false" show-icon
        :title="`已入库 ${created.length} 台：${created[0]} ~ ${created[created.length - 1]}`" />
    </template>

    <template #footer>
      <el-button @click="close">{{ created.length ? '完成' : '取消' }}</el-button>
      <el-button v-if="!created.length" type="primary" :loading="importing"
        :disabled="!result || result.errors.length > 0" @click="doImport">
        确认导入
      </el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { api, saveBlob } from '../api'
import type { ImportResult } from '../api/types'

defineProps<{ modelValue: boolean }>()
const emit = defineEmits<{ 'update:modelValue': [boolean]; imported: [] }>()

const file = ref<File | null>(null)
const result = ref<ImportResult | null>(null)
const created = ref<string[]>([])
const checking = ref(false)
const importing = ref(false)
const step = computed(() => (created.value.length ? 3 : result.value && !result.value.errors.length ? 2 : file.value ? 1 : 0))

async function downloadTemplate() { saveBlob(await api.importTemplate(), 'device-import-template.xlsx') }

async function onPick(e: Event) {
  const input = e.target as HTMLInputElement
  file.value = input.files?.[0] ?? null
  input.value = ''
  result.value = null
  created.value = []
  if (!file.value) return
  checking.value = true
  try { result.value = await api.importDevices(file.value, true) } finally { checking.value = false }
}

async function doImport() {
  importing.value = true
  try {
    const r = await api.importDevices(file.value!, false)
    result.value = r
    created.value = r.created
    if (r.created.length) emit('imported')
  } finally { importing.value = false }
}

function close() {
  emit('update:modelValue', false)
  file.value = null
  result.value = null
  created.value = []
}
</script>

<style scoped>
.pick { display: inline-block; margin-right: 8px; }
.muted { color: #909399; font-size: 13px; }
</style>
