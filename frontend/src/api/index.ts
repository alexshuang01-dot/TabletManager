import { http } from './client'
import type {
  ActivitySummary, Application, Dashboard, Device, Employee, EmployeeAdmin, EmployeeForm, Holdings, IdleDevice, IdleReport, Loan, LoanRequest,
  ImportResult, LoanRequestCreate, OffboardResult, Overview, Photo, Thresholds, Transaction, TrendPoint,
  TxFilter, TxRecord,
} from './types'

const d = <T>(p: Promise<{ data: T }>) => p.then((r) => r.data)

export const api = {
  devUsers: () => d(http.get<Employee[]>('/auth/dev-users')),
  devLogin: (employee_id: number) =>
    d(http.post<{ access_token: string; user: Employee }>('/auth/dev-login', { employee_id })),

  // 管理员
  dashboard: () => d(http.get<Dashboard>('/stats/dashboard')),
  overview: () => d(http.get<Overview>('/stats/overview')),
  trend: (months: number) => d(http.get<TrendPoint[]>('/stats/trend', { params: { months } })),
  txSearch: (f: TxFilter, page: number, page_size: number) =>
    d(http.get<{ total: number; items: TxRecord[] }>('/stats/transactions', { params: { ...f, page, page_size } })),
  exportDevices: () => d(http.get<Blob>('/stats/export/devices', { responseType: 'blob' })),
  exportTransactions: (f: TxFilter) => d(http.get<Blob>('/stats/export/transactions', { params: f, responseType: 'blob' })),
  employees: (role?: string) => d(http.get<Employee[]>('/employees', { params: { role } })),
  manageEmployees: (params: { q?: string; role?: string; include_inactive?: boolean }) =>
    d(http.get<EmployeeAdmin[]>('/employees/manage', { params })),
  createEmployee: (body: EmployeeForm) => d(http.post<EmployeeAdmin>('/employees', body)),
  updateEmployee: (id: number, body: Partial<EmployeeForm>) => d(http.patch<EmployeeAdmin>(`/employees/${id}`, body)),
  holdings: (id: number) => d(http.get<Holdings>(`/employees/${id}/holdings`)),
  deactivate: (id: number, body: { recall_owned: boolean; reason?: string }) =>
    d(http.post<OffboardResult>(`/employees/${id}/deactivate`, body)),
  activate: (id: number) => d(http.post<EmployeeAdmin>(`/employees/${id}/activate`)),
  devices: (params: { status?: string; q?: string }) => d(http.get<Device[]>('/devices', { params })),
  createDevice: (body: Partial<Device>) => d(http.post<Device>('/devices', body)),
  updateDevice: (id: number, body: Partial<Device>) => d(http.patch<Device>(`/devices/${id}`, body)),
  scrap: (id: number, reason: string) => d(http.post<Device>(`/devices/${id}/scrap`, { reason })),
  photos: (deviceId: number) => d(http.get<Photo[]>(`/devices/${deviceId}/photos`)),
  uploadPhoto: (deviceId: number, file: File) => {
    const fd = new FormData()
    fd.append('file', file)
    return d(http.post<Photo>(`/devices/${deviceId}/photos`, fd))
  },
  deletePhoto: (id: number) => http.delete(`/photos/${id}`),
  photoBlob: (id: number) => d(http.get<Blob>(`/photos/${id}`, { responseType: 'blob' })),
  importTemplate: () => d(http.get<Blob>('/devices/import-template', { responseType: 'blob' })),
  importDevices: (file: File, dry_run: boolean) => {
    const fd = new FormData()
    fd.append('file', file)
    return d(http.post<ImportResult>('/devices/import', fd, { params: { dry_run } }))
  },
  deviceHistory: (id: number) => d(http.get<Transaction[]>(`/devices/${id}/transactions`)),
  assign: (id: number, employee_id: number) => d(http.post<Device>(`/devices/${id}/assign`, { employee_id })),
  cancelAssign: (id: number) => d(http.post<Device>(`/devices/${id}/cancel-assign`, {})),
  recall: (id: number, reason: string) => d(http.post<Device>(`/devices/${id}/recall`, { reason })),
  acceptReturn: (id: number, reason?: string) => d(http.post<Device>(`/devices/${id}/accept-return`, { reason })),
  applications: (status?: string) => d(http.get<Application[]>('/applications', { params: { status } })),
  approve: (id: number, device_id: number, comment?: string) =>
    d(http.post<Application>(`/applications/${id}/approve`, { device_id, comment })),
  reject: (id: number, comment: string) => d(http.post<Application>(`/applications/${id}/reject`, { comment })),
  loanRequests: (status?: string) => d(http.get<LoanRequest[]>('/loan-requests', { params: { status } })),
  approveLoan: (id: number, device_ids: number[], comment?: string) =>
    d(http.post<LoanRequest>(`/loan-requests/${id}/approve`, { device_ids, comment })),
  rejectLoan: (id: number, comment: string) => d(http.post<LoanRequest>(`/loan-requests/${id}/reject`, { comment })),
  loans: (open_only = true) => d(http.get<Loan[]>('/loans', { params: { open_only } })),
  cancelLoan: (deviceId: number) => d(http.post<Device>(`/devices/${deviceId}/cancel-loan`, {})),
  acceptLoan: (deviceId: number, reason?: string) => d(http.post<Device>(`/devices/${deviceId}/accept-loan`, { reason })),
  activities: () => d(http.get<ActivitySummary[]>('/activities')),
  idleDevices: (min_level = 0) => d(http.get<IdleDevice[]>('/idle/devices', { params: { min_level } })),
  idleReports: (status?: string) => d(http.get<IdleReport[]>('/idle/reports', { params: { status } })),
  reviewIdle: (id: number, decision: 'recall' | 'keep', comment?: string) =>
    d(http.post<IdleReport>(`/idle/reports/${id}/review`, { decision, comment })),
  thresholds: () => d(http.get<Thresholds>('/settings/idle-thresholds')),
  saveThresholds: (days: number[]) => d(http.put<Thresholds>('/settings/idle-thresholds', { days })),

  // 销售
  myDevices: () => d(http.get<Device[]>('/my/devices')),
  myDeviceHistory: (id: number) => d(http.get<Transaction[]>(`/my/devices/${id}/transactions`)),
  sign: (id: number) => d(http.post<Device>(`/my/devices/${id}/sign`)),
  returnDevice: (id: number, reason?: string) => d(http.post<Device>(`/my/devices/${id}/return`, { reason })),
  apply: (reason: string) => d(http.post<Application>('/applications', { reason })),
  myApplications: () => d(http.get<Application[]>('/applications/mine')),
  cancelApplication: (id: number) => d(http.post<Application>(`/applications/${id}/cancel`)),
  applyLoan: (body: LoanRequestCreate) => d(http.post<LoanRequest>('/loan-requests', body)),
  myLoanRequests: () => d(http.get<LoanRequest[]>('/loan-requests/mine')),
  cancelLoanRequest: (id: number) => d(http.post<LoanRequest>(`/loan-requests/${id}/cancel`)),
  myLoans: () => d(http.get<Loan[]>('/my/loans')),
  myUsage: () => d(http.get<IdleDevice[]>('/my/usage')),
  confirmUse: (id: number, note?: string) => http.post(`/my/devices/${id}/confirm-use`, { note }),
  reportIdle: (id: number, reason: string) => http.post(`/my/devices/${id}/report-idle`, { reason }),
}

export const fmtTime = (s: string | null) => (s ? new Date(s).toLocaleString('zh-CN', { hour12: false }) : '-')

export function saveBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  document.body.appendChild(a)  // 部分浏览器要求链接在文档中，download 文件名才生效
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
