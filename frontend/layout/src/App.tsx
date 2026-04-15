import { useEffect, useMemo, useState } from "react"
import { HashRouter, Navigate, Route, Routes } from "react-router-dom"
import { api } from "../services/api"
import Header from "./components/Header"
import type {
  AdminSummary,
  AuthUser,
  DashboardResponse,
  Employee,
  NotificationItem,
  RequestStatus,
  RoleDefinition,
  VacationRequest,
} from "./data/vacationData"
import Administracao from "./pages/Administracao"
import Aprovacoes from "./pages/Aprovacoes"
import Dashboard from "./pages/Dashboard"
import Funcionarios from "./pages/Funcionarios"
import Login from "./pages/Login"
import Solicitacoes from "./pages/Solicitacoes"

const STORAGE_KEY = "serec-auth-user"

function App() {
  const [employees, setEmployees] = useState<Employee[]>([])
  const [requests, setRequests] = useState<VacationRequest[]>([])
  const [notifications, setNotifications] = useState<NotificationItem[]>([])
  const [isLoading, setIsLoading] = useState(true)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [user, setUser] = useState<AuthUser | null>(() => {
    const stored = window.localStorage.getItem(STORAGE_KEY)
    return stored ? (JSON.parse(stored) as AuthUser) : null
  })

  const loadDashboard = async () => {
    setIsLoading(true)
    setLoadError(null)

    try {
      const response = await api.get<DashboardResponse>("/painel-ferias")
      setEmployees(response.data.employees)
      setRequests(response.data.requests)
    } catch {
      setEmployees([])
      setRequests([])
      setLoadError("Nao foi possivel carregar os dados da API.")
    } finally {
      setIsLoading(false)
    }
  }

  const loadNotifications = async (matricula: string) => {
    try {
      const response = await api.get<NotificationItem[]>(`/notificacoes/${matricula}`)
      setNotifications(response.data)
    } catch {
      setNotifications([])
    }
  }

  useEffect(() => {
    if (!user) {
      setIsLoading(false)
      setNotifications([])
      return
    }

    void Promise.all([loadDashboard(), loadNotifications(user.matricula)])
  }, [user])

  const managements = useMemo(() => {
    const groups = new Set(employees.map((employee) => employee.management))
    return ["Todas", ...Array.from(groups)]
  }, [employees])

  const refreshAll = async () => {
    await loadDashboard()
    if (user) {
      await loadNotifications(user.matricula)
    }
  }

  const updateRequestStatus = async (
    id: number,
    status: RequestStatus,
    observation = "",
  ) => {
    const currentRequest = requests.find((request) => request.id === id)

    if (
      status === "aprovado" &&
      (
        currentRequest?.status === "aprovado" ||
        currentRequest?.status === "finalizado"
      )
    ) {
      window.alert("Solicitacao ja esta concluida.")
      return
    }

    try {
      const response = await api.post<{ message?: string }>(`/solicitacoes/${id}/status`, {
        status,
        observacao: observation,
        revisor_matricula: user?.matricula ?? "",
        revisor_nome: user?.name ?? "",
      })
      await refreshAll()
      window.alert(response.data.message ?? "Status atualizado com sucesso.")
    } catch (error: any) {
      window.alert(error?.response?.data?.detail ?? "Nao foi possivel atualizar a solicitacao.")
    }
  }

  const normalizeDateInput = (value: string) => {
    const trimmed = value.trim()

    if (/^\d{4}-\d{2}-\d{2}$/.test(trimmed)) {
      return trimmed
    }

    const match = trimmed.match(/^(\d{2})\/(\d{2})\/(\d{4})$/)
    if (!match) {
      return null
    }

    const [, day, month, year] = match
    return `${year}-${month}-${day}`
  }

  const editRequest = async (request: VacationRequest) => {
    const startDateInput = window.prompt(
      "Informe a nova data de inicio (dd/mm/aaaa ou aaaa-mm-dd):",
      request.startDate,
    )

    if (startDateInput === null) {
      return
    }

    const normalizedStartDate = normalizeDateInput(startDateInput)
    if (!normalizedStartDate) {
      window.alert("Data invalida. Use dd/mm/aaaa ou aaaa-mm-dd.")
      return
    }

    const daysInput = window.prompt(
      "Informe a nova quantidade de dias:",
      String(request.daysRequested),
    )

    if (daysInput === null) {
      return
    }

    const normalizedDays = Number(daysInput)
    if (!Number.isInteger(normalizedDays) || normalizedDays <= 0) {
      window.alert("Quantidade de dias invalida.")
      return
    }

    const acquisitionPeriodInput = window.prompt(
      "Informe o novo periodo aquisitivo:",
      request.acquisitionPeriod,
    )

    if (acquisitionPeriodInput === null) {
      return
    }

    try {
      await api.put(`/solicitacoes/${request.id}`, {
        data_inicio: normalizedStartDate,
        periodo_aquisitivo: acquisitionPeriodInput.trim(),
        dias: normalizedDays,
      })
      await refreshAll()
    } catch (error: any) {
      window.alert(error?.response?.data?.detail ?? "Nao foi possivel editar a solicitacao.")
    }
  }

  const addRequest = async (payload: {
    matricula: string
    startDate: string
    daysRequested: number
    acquisitionPeriod: string
  }) => {
    try {
      await api.post("/solicitacoes", {
        matricula: payload.matricula,
        data_inicio: payload.startDate,
        periodo_aquisitivo: payload.acquisitionPeriod,
        dias: payload.daysRequested,
        solicitante_matricula: user?.matricula ?? "",
        solicitante_nome: user?.name ?? "",
      })
      await refreshAll()
    } catch (error: any) {
      window.alert(error?.response?.data?.detail ?? "Nao foi possivel salvar a solicitacao.")
    }
  }

  const handleLogin = async (matricula: string, senha: string) => {
    try {
      const response = await api.post<{ user: AuthUser }>("/auth/login", {
        matricula,
        senha,
      })
      setUser(response.data.user)
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(response.data.user))
    } catch (error: any) {
      window.alert(error?.response?.data?.detail ?? "Falha no login.")
    }
  }

  const handleLogout = () => {
    setUser(null)
    window.localStorage.removeItem(STORAGE_KEY)
  }

  const loadAdminSummary = async () => {
    const response = await api.get<AdminSummary>("/admin/summary")
    return response.data
  }

  const saveEmployee = async (payload: {
    matricula: string
    nome: string
    cpf: string
    regime: string
    cargo: string
    funcao: string
    gerencia: string
    data_admissao: string
  }) => {
    try {
      const response = await api.post<{ message?: string }>("/funcionarios", payload)
      await refreshAll()
      window.alert(response.data.message ?? "Funcionario salvo com sucesso.")
    } catch (error: any) {
      window.alert(error?.response?.data?.detail ?? "Nao foi possivel salvar o funcionario.")
      throw error
    }
  }

  const updateEmployee = async (
    matricula: string,
    payload: {
      matricula: string
      nome: string
      cpf: string
      regime: string
      cargo: string
      funcao: string
      gerencia: string
      data_admissao: string
    },
  ) => {
    try {
      const response = await api.put<{ message?: string }>(`/funcionarios/${matricula}`, payload)
      await refreshAll()
      window.alert(response.data.message ?? "Funcionario atualizado com sucesso.")
    } catch (error: any) {
      window.alert(error?.response?.data?.detail ?? "Nao foi possivel atualizar o funcionario.")
      throw error
    }
  }

  const deleteEmployee = async (matricula: string) => {
    try {
      const response = await api.delete<{ message?: string }>(`/funcionarios/${matricula}`)
      await refreshAll()
      window.alert(response.data.message ?? "Funcionario removido com sucesso.")
    } catch (error: any) {
      window.alert(error?.response?.data?.detail ?? "Nao foi possivel remover o funcionario.")
      throw error
    }
  }

  const saveUser = async (payload: {
    matricula: string
    senha: string
    role_key: string
    ativo: boolean
  }) => {
    await api.post("/admin/users", payload)
  }

  const deleteUser = async (matricula: string) => {
    await api.delete(`/admin/users/${matricula}`)
  }

  const saveRole = async (roleKey: string, payload: Omit<RoleDefinition, "key">) => {
    await api.put(`/admin/roles/${roleKey}`, payload)
  }

  const markNotificationAsRead = async (notificationId: number) => {
    await api.post(`/notificacoes/${notificationId}/visualizar`)
    if (user) {
      await loadNotifications(user.matricula)
    }
  }

  const printApprovedRequest = (requestId: number) => {
    window.open(`/api/solicitacoes/${requestId}/comprovante`, "_blank", "noopener,noreferrer")
  }

  const uploadSignedForm = async (requestId: number, file: File) => {
    const formData = new FormData()
    formData.append("arquivo", file)

    try {
      const response = await api.post<{ message?: string }>(
        `/solicitacoes/${requestId}/formulario-assinado`,
        formData,
        {
          headers: {
            "Content-Type": "multipart/form-data",
          },
        },
      )
      await refreshAll()
      window.alert(response.data.message ?? "Formulario assinado anexado com sucesso.")
    } catch (error: any) {
      window.alert(error?.response?.data?.detail ?? "Nao foi possivel anexar o formulario assinado.")
      throw error
    }
  }

  const openSignedForm = (requestId: number) => {
    window.open(
      `/api/solicitacoes/${requestId}/formulario-assinado`,
      "_blank",
      "noopener,noreferrer",
    )
  }

  const nextNotification = notifications.find((notification) => !notification.readAt) ?? null

  return (
    <HashRouter>
      {user ? (
        <div className="app-shell">
          <Header user={user} onLogout={handleLogout} />

          {nextNotification ? (
            <div className="notification-overlay" role="presentation">
              <section className="notification-modal" role="dialog" aria-modal="true">
                <p className="eyebrow">Notificacao</p>
                <h3>{nextNotification.title}</h3>
                <p className="section-copy">{nextNotification.message}</p>
                <div className="action-row">
                  <button
                    type="button"
                    className="btn btn-primary"
                    onClick={() => void markNotificationAsRead(nextNotification.id)}
                  >
                    Fechar
                  </button>
                </div>
              </section>
            </div>
          ) : null}

          {isLoading ? (
            <div className="loading-state">Carregando dados...</div>
          ) : loadError ? (
            <div className="loading-state">{loadError}</div>
          ) : (
            <Routes>
              <Route path="/login" element={<Navigate to="/" replace />} />
              <Route
                path="/"
                element={
                  <Dashboard
                    employees={employees}
                    requests={requests}
                    managements={managements}
                    onUpdateStatus={updateRequestStatus}
                    onEditRequest={editRequest}
                  />
                }
              />
              <Route
                path="/funcionarios"
                element={
                  <Funcionarios employees={employees} managements={managements} />
                }
              />
              <Route
                path="/solicitacoes"
                element={
                  user.permissions.canRequest
                    ? (
                        <Solicitacoes
                          employees={employees}
                          requests={requests}
                          managements={managements}
                          onSubmitRequest={addRequest}
                          onEditRequest={editRequest}
                          onPrintRequest={printApprovedRequest}
                          onUploadSignedForm={uploadSignedForm}
                          onOpenSignedForm={openSignedForm}
                          currentUserMatricula={user.matricula}
                        />
                      )
                    : <Navigate to="/" replace />
                }
              />
              <Route
                path="/aprovacoes"
                element={
                  user.permissions.canApprove
                    ? (
                        <Aprovacoes
                          requests={requests}
                          managements={managements}
                          onUpdateStatus={updateRequestStatus}
                          onEditRequest={editRequest}
                          onPrintRequest={printApprovedRequest}
                          onUploadSignedForm={uploadSignedForm}
                          onOpenSignedForm={openSignedForm}
                        />
                      )
                    : <Navigate to="/" replace />
                }
              />
              <Route
                path="/administracao"
                element={
                  user.permissions.canManageEmployees || user.permissions.canManageUsers
                    ? (
                        <Administracao
                          canManageEmployees={user.permissions.canManageEmployees}
                          canManageUsers={user.permissions.canManageUsers}
                          loadSummary={loadAdminSummary}
                          onSaveEmployee={saveEmployee}
                          onUpdateEmployee={updateEmployee}
                          onDeleteEmployee={deleteEmployee}
                          onSaveUser={saveUser}
                          onDeleteUser={deleteUser}
                          onSaveRole={saveRole}
                        />
                      )
                    : <Navigate to="/" replace />
                }
              />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          )}
        </div>
      ) : (
        <Routes>
          <Route path="/login" element={<Login onLogin={handleLogin} />} />
          <Route path="*" element={<Navigate to="/login" replace />} />
        </Routes>
      )}
    </HashRouter>
  )
}

export default App
