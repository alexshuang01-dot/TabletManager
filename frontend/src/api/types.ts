export type Role = 'admin' | 'sales'
export type DeviceStatus = 'in_stock' | 'pending_sign' | 'assigned' | 'returning' | 'loaned' | 'repairing' | 'scrapped'

export interface Employee { id: number; name: string; department: string | null; role: Role; active: boolean }
export interface EmployeeBrief { id: number; name: string }

export interface Device {
  id: number; code: string; brand: string; model: string; color: string | null
  sn: string; imei: string | null; storage: string | null
  purchase_date: string | null; purchase_price: string | null
  accessories: string | null; remark: string | null
  status: DeviceStatus; owner: EmployeeBrief | null; holder: EmployeeBrief | null
  created_at: string
}

export interface Transaction {
  id: number; action: string; from_status: string | null; to_status: string
  from_holder: EmployeeBrief | null; to_holder: EmployeeBrief | null
  operator: EmployeeBrief; reason: string | null; created_at: string
}

export interface Application {
  id: number; applicant: EmployeeBrief; reason: string
  status: 'pending' | 'approved' | 'rejected' | 'cancelled'
  approver: EmployeeBrief | null; approved_at: string | null; approve_comment: string | null
  device: Device | null; created_at: string
}

export interface Dashboard {
  total: number; by_status: Record<DeviceStatus, number>
  pending_applications: number; pending_sign: number; returning: number
  utilization: number; holders: { employee_id: number; name: string; count: number }[]
}

export const STATUS_LABEL: Record<string, string> = {
  in_stock: '在库', pending_sign: '待签收', assigned: '长期配备', returning: '归还中',
  loaned: '临时借出', repairing: '维修中', scrapped: '已报废',
}
export const STATUS_TAG: Record<string, 'success' | 'warning' | 'info' | 'danger' | 'primary'> = {
  in_stock: 'success', pending_sign: 'warning', assigned: 'primary', returning: 'warning',
  loaned: 'primary', repairing: 'danger', scrapped: 'info',
}
export const ACTION_LABEL: Record<string, string> = {
  stock_in: '采购入库', assign: '分配', cancel_assign: '撤销分配', sign: '签收',
  return_request: '提交归还', recall: '发起回收', accept_return: '验收入库',
}
export const APP_STATUS_LABEL: Record<string, string> = {
  pending: '待审批', approved: '已通过', rejected: '已驳回', cancelled: '已撤回',
}
