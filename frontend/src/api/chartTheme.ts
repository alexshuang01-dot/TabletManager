// 图表配色与样式规范（与 dataviz 参考色板一致，已用校验脚本验证色弱可区分）
export const C = {
  text: '#303133',
  textSecondary: '#606266',
  muted: '#909399',
  grid: '#ebeef5',
  surface: '#ffffff',
  // 分类色：固定顺序取用，不循环
  series: ['#257de0', '#f47230', '#00b894', '#f2a600'],
}

export const axisCommon = {
  axisLine: { show: false },
  axisTick: { show: false },
  axisLabel: { color: C.muted, fontSize: 12 },
  splitLine: { lineStyle: { color: C.grid } },
}

export const tooltipCommon = {
  backgroundColor: '#fff',
  borderColor: C.grid,
  textStyle: { color: C.text, fontSize: 12 },
  extraCssText: 'box-shadow: 0 2px 8px rgba(0,0,0,.08);',
}
