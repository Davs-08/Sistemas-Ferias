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
  openAcquisitionPeriodsCount?: number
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
    gozoStartDate?: string
    acquisitionPeriod?: string
    acquisitionPeriodStart?: string
    acquisitionPeriodEnd?: string
    expiryDate?: string
  } | null
}

export type RequestStatus =
  | "pendente"
  | "solicitado"
  | "em_validacao"
  | "aprovado"
  | "reprovado"
  | "finalizado"
  | "nao_gozado"

export type EditRequestStatus =
  | "pendente_requerimento"
  | "pendente_assinatura"
  | "em_validacao"
  | "aprovado"
  | "reprovado"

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
  requestFormFileName?: string
  requestFormUploadedAt?: string
  hasRequestForm?: boolean
  signedFormFileName?: string
  signedFormUploadedAt?: string
  hasSignedForm?: boolean
  vacationAttestation?: "sim" | "nao" | null
  vacationAttested?: boolean
  vacationAttestedAt?: string
  vacationAttestedByMatricula?: string
  vacationAttestedByName?: string
  vacationAttestationObservation?: string
  editStatus?: EditRequestStatus | null
  editRequestedStartDate?: string | null
  editRequestedDays?: number | null
  editRequestedEndDate?: string | null
  editRequestFileName?: string
  editRequestUploadedAt?: string
  hasEditRequest?: boolean
  editDocumentFileName?: string
  editDocumentUploadedAt?: string
  hasEditDocument?: boolean
  editObservation?: string
  editReviewerMatricula?: string
  editReviewerName?: string
  editReviewedAt?: string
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
  management: string
  roleKey: string
  roleName: string
  mustChangePassword?: boolean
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
  management?: string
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
