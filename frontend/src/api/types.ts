export type Role = 'admin' | 'sales'
export type DeviceStatus =
  | 'in_stock' | 'pending_sign' | 'assigned' | 'returning'
  | 'loan_pending' | 'loaned' | 'loan_returning' | 'repairing' | 'scrapped'

export interface Employee { id: number; name: string; department: string | null; role: Role; active: boolean }
export interface EmployeeBrief { id: number; name: string }

export interface EmployeeAdmin extends Employee {
  mobile: string | null; dingtalk_userid: string | null; deactivated_at: string | null; created_at: string
  owned_count: number; held_count: number
}
export interface EmployeeForm {
  name: string; department: string | null; mobile: string | null; role: Role; dingtalk_userid: string | null
}
export interface Holdings { devices: Device[]; pending_applications: number; pending_loan_requests: number }
export interface OffboardResult {
  recalled: string[]; cancelled_assign: string[]; cancelled_loans: string[]; cancelled_requests: number
  follow_up: { code: string; note: string }[]
}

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

export interface Activity { id: number; name: string; activity_date: string; location: string | null }
export interface ActivitySummary extends Activity { request_count: number; device_count: number; active_count: number }

export interface Loan {
  id: number; request_id: number; device: Device; borrower: EmployeeBrief
  original_owner: EmployeeBrief | null; due_date: string
  status: 'pending_sign' | 'active' | 'returning' | 'closed' | 'cancelled'
  signed_at: string | null; closed_at: string | null; overdue: boolean
}

export interface LoanRequest {
  id: number; applicant: EmployeeBrief; activity: Activity
  start_date: string; due_date: string; quantity: number; users: string | null; remark: string | null
  status: 'pending' | 'approved' | 'completed' | 'rejected' | 'cancelled'
  approver: EmployeeBrief | null; approved_at: string | null; approve_comment: string | null
  loans: Loan[]; created_at: string
}

export interface LoanRequestCreate {
  activity_name: string; activity_date: string; location: string | null
  start_date: string; due_date: string; quantity: number; users: string | null; remark: string | null
}

export interface IdleReport {
  id: number; device: Device; employee: EmployeeBrief; reason: string
  status: 'pending' | 'recalled' | 'kept' | 'withdrawn' | 'returned'
  reviewer: EmployeeBrief | null; reviewed_at: string | null; review_comment: string | null; created_at: string
}

export interface IdleDevice {
  device: Device; owner: EmployeeBrief; last_used_at: string; last_used_source: string
  idle_days: number; level: number; level_label: string
  pending_report: { id: number; reason: string; status: string; created_at: string } | null
}

export interface Photo { id: number; original_name: string | null; content_type: string; size: number; created_at: string }
export interface ImportResult { total: number; errors: { row: number; field: string; message: string }[]; created: string[] }

export interface Thresholds { days: number[]; labels: string[] }

export const IDLE_LEVEL_TAG: ('success' | 'info' | 'warning' | 'danger')[] = ['success', 'info', 'warning', 'danger', 'danger']
export const IDLE_REPORT_STATUS_LABEL: Record<string, string> = {
  pending: '待处理', recalled: '已回收', kept: '继续配备', withdrawn: '已撤回', returned: '已归还',
}

export interface Dashboard {
  total: number; by_status: Record<DeviceStatus, number>
  pending_applications: number; pending_sign: number; returning: number
  pending_loan_requests: number; overdue_loans: number
  idle_warning: number; idle_suggest_recall: number; pending_idle_reports: number
  utilization: number; holders: { employee_id: number; name: string; count: number }[]
}

export const STATUS_LABEL: Record<string, string> = {
  in_stock: '在库', pending_sign: '待签收', assigned: '长期配备', returning: '归还中',
  loan_pending: '借出待签收', loaned: '临时借出', loan_returning: '借用归还中',
  repairing: '维修中', scrapped: '已报废',
}
export const STATUS_TAG: Record<string, 'success' | 'warning' | 'info' | 'danger' | 'primary'> = {
  in_stock: 'success', pending_sign: 'warning', assigned: 'primary', returning: 'warning',
  loan_pending: 'warning', loaned: 'primary', loan_returning: 'warning', repairing: 'danger', scrapped: 'info',
}
export const ACTION_LABEL: Record<string, string> = {
  stock_in: '采购入库', assign: '分配', cancel_assign: '撤销分配', sign: '签收',
  return_request: '提交归还', recall: '发起回收', accept_return: '验收入库',
  loan_out: '临时借出', loan_cancel: '撤销借出', loan_sign: '借用签收',
  loan_return_request: '借用归还', loan_accept: '借用验收', scrap: '报废',
}
export const APP_STATUS_LABEL: Record<string, string> = {
  pending: '待审批', approved: '已通过', rejected: '已驳回', cancelled: '已撤回',
}
export const LOAN_REQ_STATUS_LABEL: Record<string, string> = {
  pending: '待审批', approved: '借用中', completed: '已完成', rejected: '已驳回', cancelled: '已撤回',
}
export const LOAN_STATUS_LABEL: Record<string, string> = {
  pending_sign: '待签收', active: '使用中', returning: '归还中', closed: '已归还', cancelled: '已撤销',
}

export interface Overview {
  total: number; by_status: Record<DeviceStatus, number>; utilization: number
  idle_levels: number[]; idle_level_labels: string[]; loans_this_month: number
  by_department: { department: string; count: number }[]
  by_model: { model: string; total: number; in_use: number }[]
  holders: { employee_id: number; name: string; department: string | null; owned: number; borrowing: number; max_idle_days: number | null }[]
}
export interface TrendPoint {
  month: string; stock_in: number; assigned: number; loaned: number; returned: number
  utilization: number | null; total: number
}
export interface TxRecord extends Transaction { device: { id: number; code: string; brand: string; model: string } }
export interface TxFilter { employee_id?: number; q?: string; action?: string; date_from?: string; date_to?: string }
