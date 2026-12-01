# Tablet Manager · 平板资产与调度管理系统

v0.2：长期配备 + 活动临时借用。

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
  routers/               API：auth, employees, devices, applications, loans, my, stats
frontend/src/
  views/admin/           仪表盘、设备档案（入库/分配/回收/验收/流转记录）、配备审批、临时借用管理
  views/mobile/          我的设备（签收/归还）、申请配备、活动借用、我的申请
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
| repairing / scrapped | 维修中 / 报废 | 已预留，下一阶段实现 |

`devices` 表把 `owner_id`（长期配备归属人）和 `holder_id`（当前持有人）分开存，为后续"临时借用不覆盖长期配备关系"做准备。

## 权限

- 销售接口（`/api/my/*`、`/api/applications/mine`）一律按当前用户过滤。访问别人的设备返回 404，不暴露设备是否存在。
- 销售查看设备记录时，只能看到与自己相关的流转。
- 管理员接口都要求 `role=admin`。

## 当前的临时方案

- **登录**：目前用"开发登录"，直接选择员工身份进入（`ENABLE_DEV_LOGIN=true`）。接入钉钉后改为免登：`code → userid → employees.dingtalk_userid`。上线前必须关闭开发登录，并修改 `JWT_SECRET`。
- **建表**：用 `create_all` 自动建表。表结构稳定后切换到 Alembic 迁移。

## 后续路线

1. 钉钉免登 + 通讯录同步 + 工作通知（待签收、审批结果、借用逾期提醒）
2. 闲置管理：使用情况反馈、预警阈值配置、闲置申报
3. 维修管理
4. 设备照片上传、统计报表
