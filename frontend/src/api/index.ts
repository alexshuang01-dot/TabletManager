import { http } from './client'
import type {
  ActivitySummary, Application, Dashboard, Device, Employee, Loan, LoanRequest, LoanRequestCreate, Transaction,
} from './types'

const d = <T>(p: Promise<{ data: T }>) => p.then((r) => r.data)

export const api = {
  devUsers: () => d(http.get<Employee[]>('/auth/dev-users')),
  devLogin: (employee_id: number) =>
    d(http.post<{ access_token: string; user: Employee }>('/auth/dev-login', { employee_id })),

  // 管理员
  dashboard: () => d(http.get<Dashboard>('/stats/dashboard')),
  employees: (role?: string) => d(http.get<Employee[]>('/employees', { params: { role } })),
  devices: (params: { status?: string; q?: string }) => d(http.get<Device[]>('/devices', { params })),
  createDevice: (body: Partial<Device>) => d(http.post<Device>('/devices', body)),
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
}

export const fmtTime = (s: string | null) => (s ? new Date(s).toLocaleString('zh-CN', { hour12: false }) : '-')
