# Tablet Manager · 平板资产与调度管理系统

v0.5：长期配备、活动临时借用、闲置管理、人员管理、设备档案（批量导入 / 照片 / 报废）、数据统计。

**长期配备**

```
管理员采购入库 → 销售申请 → 管理员审批并指定设备 → 销售签收
            → 销售归还 / 管理员回收 → 管理员验收 → 回到库存
```

**活动临时借用**

```
销售填写活动信息申请 N 台 → 管理员审批并选设备（在库，或从他人长期配备中临时调出）
  → 借用人签收 → 活动使用 → 归还 → 管理员验收
  → 设备回到原长期配备人（没有则回库存）
```

- 临时借用不覆盖长期配备关系：借出期间 `owner_id` 不变，只改 `holder_id`；原配备人在"我的设备"里能看到设备被调出给了谁。
- 不能借给设备的长期配备人本人；借出期间原配备人不能归还，管理员也不能回收这台设备。
- 同名同日期的活动自动合并为一个活动。
- 超过预计归还日期仍未验收的借用，标记为逾期，并在仪表盘中计数。

**闲置管理**

- 最后使用日期取以下三者中最晚的一个：签收时间、配备人确认"仍在使用"的时间、活动借用验收归还的时间。
- 闲置天数 = 今天 − 最后使用日期，按 Asia/Shanghai 时区计算。阈值默认 15 / 30 / 60 / 90 天，分别对应关注 / 提醒 / 重点预警 / 建议回收，管理员可以修改。
- 销售可以确认"仍在使用"（闲置天数清零，并撤回待处理的闲置申报），也可以主动申报闲置。
- 管理员审核闲置申报，选择回收或继续配备；也可以从闲置清单里直接发起回收。系统不会自动回收。
- 设备被回收或归还时，它的待处理闲置申报会自动关闭。

**人员管理**

- 管理员可以新增、编辑、停用、重新启用员工。至少要保留一名在职管理员；管理员不能停用自己，也不能修改自己的角色。
- 停用（离职）时：
  - 自动撤销该员工待审批的申请、未签收的分配和借出；
  - 可选择对他长期配备的设备一并发起回收；
  - 无法自动处理的设备（借用中、归还中等）列为"需跟进"。
- 已停用员工的设备如果正借给别人，借用验收后会直接回到库存，不再回到他名下。

**设备档案**

- 编辑设备信息（状态和归属不能通过编辑修改）。
- 报废：设备必须先回到库存；报废需要填写原因，且不可撤销。
- 照片：支持 JPG / PNG / WebP，单张 5MB 以内，每台最多 10 张。后端按文件头识别真实格式，不认扩展名。照片存放在 `UPLOAD_DIR` 目录，Docker 中挂载为 `uploads` 数据卷。
- Excel 批量入库：下载模板 → 上传后先校验 → 确认导入。会检查必填、格式、表内重复、与已有设备重复；只要有一行出错，整份文件都不会导入。

**数据统计**

- 指标卡：设备总数、使用率、长期配备、临时借出、在库、闲置预警。
- 月度使用率趋势：使用率 = (长期配备 + 临时借出) ÷ 未报废设备。历史月份的数值不是事先存下来的，而是用流转记录回放出每台设备在月末时的状态再计算。
- 月度流转：入库、配备签收、借用签收、归还验收的台次，可以切换为数据表查看。
- 设备状态分布、各部门持有、型号分布、销售持有情况（含最长闲置天数）。
- 流转记录查询：按人员、设备、操作类型、日期筛选，可导出 Excel；也可以导出整份设备台账。

每一步都会写入 `device_transactions` 流水，记录操作人、时间、原持有人、新持有人和原因。

## 技术栈

- 后端：Python 3.13 + FastAPI + SQLAlchemy 2 + PostgreSQL 16
- 前端：Vue 3 + TypeScript + Element Plus + Vite
  - `/admin/*`：管理员 Web 后台
  - `/m/*`：销售端 H5，后续嵌入钉钉工作台
- 部署：Docker Compose

## 启动

### Docker

```bash
docker compose up --build
```

启动后访问 http://localhost:8080 。

### 本地开发

```bash
# 需要本地 PostgreSQL，并已创建库 tablet（用户名和密码都是 tablet）
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/uvicorn app.main:app --reload --port 8000
```

```bash
cd frontend
npm install
npm run dev   # http://localhost:5173，/api 代理到 8000
```

首次启动会自动建表，并写入演示数据：1 个管理员、2 个销售、3 台设备。

### 测试

```bash
cd backend
.venv/bin/pytest    # 默认使用 tablet_test 库，会清空重建
```

## 目录

```
backend/app/
  models.py              数据表
  services/transfer.py   设备状态机。status/owner/holder 只能通过这里修改，并且必定写流水
  services/assignment.py 长期配备业务（分配/签收/归还/回收/验收）
  services/loan.py       活动临时借用业务
  services/idle.py       闲置计算、阈值、闲置申报
  services/people.py     员工停用（离职）时的设备与申请处理
  services/photos.py     设备照片存储
  services/device_import.py  Excel 批量入库
  services/stats.py      统计、趋势回放、Excel 导出
migrations/              Alembic 迁移脚本
  routers/               API：auth, employees, devices, applications, loans, idle, my, photos, stats
frontend/src/
  views/admin/           仪表盘、设备档案（入库/分配/回收/验收/流转记录）、配备审批、临时借用管理、闲置设备管理、人员管理、数据统计
  views/mobile/          我的设备（签收/归还/确认在用/申报闲置）、申请配备、活动借用、我的申请
```

## 设备状态

| 状态 | 含义 | 可执行操作 |
|---|---|---|
| in_stock | 在库 | 分配 |
| pending_sign | 已分配，待签收 | 销售签收、管理员撤销分配 |
| assigned | 长期配备中 | 销售归还、管理员回收 |
| returning | 归还中 | 管理员验收入库 |
| loan_pending | 借出待签收 | 借用人签收、管理员撤销借出 |
| loaned | 临时借出中 | 借用人归还、管理员直接验收 |
| loan_returning | 借用归还中 | 管理员验收 → 回原配备人或库存 |
| scrapped | 已报废 | 无（终态） |
| repairing | 维修中 | 已预留，维修管理阶段实现 |

`devices` 表把 `owner_id`（长期配备归属人）和 `holder_id`（当前持有人）分开存，临时借用只修改 `holder_id`。

## 权限

- 销售接口（`/api/my/*`、`/api/applications/mine`）一律按当前用户过滤。访问别人的设备返回 404，不暴露设备是否存在。
- 销售查看设备记录时，只能看到与自己相关的流转。
- 管理员接口都要求 `role=admin`。

## 数据库迁移

用 Alembic 管理表结构，服务启动时会自动执行 `upgrade head`。v0.3 及之前用 `create_all` 建的老库，也会在启动时自动接入迁移体系。

修改 `models.py` 后，生成一个新的迁移脚本：

```bash
cd backend
.venv/bin/alembic revision --autogenerate -m "说明"
```

`tests/test_migrations.py` 会检查 models 和迁移脚本是否一致，忘了生成迁移时测试会失败。

## 当前的临时方案

- **登录**：目前用"开发登录"，直接选择员工身份进入（`ENABLE_DEV_LOGIN=true`）。接入钉钉后改为免登：`code → userid → employees.dingtalk_userid`。上线前必须关闭开发登录，并修改 `JWT_SECRET`。

## 后续路线

1. 钉钉免登 + 通讯录同步 + 工作通知（待签收、审批结果、借用逾期提醒、定期询问设备是否在用）
2. 维修管理
3. 设备照片上传、统计报表
