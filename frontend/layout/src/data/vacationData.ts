export type Employee = {
  matricula: string
  name: string
  cpf?: string
  regime?: string
  role: string
  functionRole: "normal" | "gerente" | "diretor" | "secretaria_executiva" | "manager"
  management: string
  admissionDate?: string | null
  balance: number
  status: "Em ferias" | "Programado" | "Disponivel" | "Indisponivel"
  statusNote?: string
  requestBlockedReason?: string
  hasPendingRequest?: boolean
  canAccessSystem?: boolean
  availableAcquisitionPeriods: string[]
  currentVacation?: {
    startDate: string
    endDate: string
  } | null
  nextVacation?: {
    startDate: string
    endDate: string
  } | null
  plannedVacation?: {
    startDate: string
    endDate: string
    acquisitionPeriod?: string
  } | null
}

export type RequestStatus =
  | "pendente"
  | "solicitado"
  | "em_validacao"
  | "aprovado"
  | "reprovado"
  | "finalizado"

export type VacationRequest = {
  id: number
  matricula: string
  employeeId: string
  employeeName: string
  role: string
  management: string
  requestDate?: string | null
  startDate: string
  endDate?: string | null
  daysRequested: number
  acquisitionPeriod: string
  coverage?: string
  notes?: string
  status: RequestStatus
  acquisitionPeriodValid: boolean
  validationMessage?: string
  requesterMatricula?: string
  requesterName?: string
  observation?: string
  signedFormFileName?: string
  signedFormUploadedAt?: string
  hasSignedForm?: boolean
}

export type DashboardResponse = {
  employees: Employee[]
  requests: VacationRequest[]
  managements: string[]
}

export type NotificationItem = {
  id: number
  targetMatricula: string
  title: string
  message: string
  createdAt?: string | null
  readAt?: string | null
  type?: string
}

export type RolePermissions = {
  canRequest: boolean
  canApprove: boolean
  canManageEmployees: boolean
  canManageUsers: boolean
}

export type AuthUser = {
  matricula: string
  name: string
  employeeRole: string
  functionRole: string
  roleKey: string
  roleName: string
  permissions: RolePermissions
}

export type RoleDefinition = {
  key: string
  name: string
  canRequest: boolean
  canApprove: boolean
  canManageEmployees: boolean
  canManageUsers: boolean
}

export type SystemUser = {
  matricula: string
  name: string
  employeeRole: string
  functionRole: string
  roleKey: string
  roleName: string
  ativo: boolean
}

export type AdminSummary = {
  employees: Employee[]
  eligibleEmployees: Employee[]
  users: SystemUser[]
  roles: RoleDefinition[]
}
