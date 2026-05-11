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
  RoleDefinition,
  VacationRequest,
} from "./data/vacationData"
import Administracao from "./pages/Administracao"
import Aprovacoes from "./pages/Aprovacoes"
import Dashboard from "./pages/Dashboard"
import Funcionarios from "./pages/Funcionarios"
import Login, { FirstAccessPassword } from "./pages/Login"
import Solicitacoes from "./pages/Solicitacoes"

const LEGACY_STORAGE_KEY = "serec-auth-user"
const STORAGE_KEY = "serec-auth-user-v2"

function App() {
  const [employees, setEmployees] = useState<Employee[]>([])
  const [requests, setRequests] = useState<VacationRequest[]>([])
  const [notifications, setNotifications] = useState<NotificationItem[]>([])
  const [isLoading, setIsLoading] = useState(true)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [user, setUser] = useState<AuthUser | null>(() => {
    window.localStorage.removeItem(LEGACY_STORAGE_KEY)
    const stored = window.localStorage.getItem(STORAGE_KEY)
    if (!stored) {
      return null
    }

    try {
      const storedUser = JSON.parse(stored) as AuthUser
      if (storedUser.mustChangePassword) {
        window.localStorage.removeItem(STORAGE_KEY)
        return null
      }
      return storedUser
    } catch {
      window.localStorage.removeItem(STORAGE_KEY)
      return null
    }
  })
  const [firstAccess, setFirstAccess] = useState<{
    matricula: string
    senhaAtual: string
    user: AuthUser
  } | null>(null)

  const loadDashboard = async () => {
    setIsLoading(true)
    setLoadError(null)

    try {
      const response = await api.get<DashboardResponse>("/painel-ferias", {
        params: {
          viewer_matricula: user?.matricula ?? "",
        },
      })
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

  const deleteRequest = async (request: VacationRequest) => {
    const confirmed = window.confirm(
      `Deseja mesmo excluir as ferias de ${request.employeeName}?`,
    )
    if (!confirmed) {
      return
    }

    try {
      const response = await api.delete<{ message?: string }>(`/solicitacoes/${request.id}`)
      await refreshAll()
      window.alert(response.data.message ?? "Ferias excluidas com sucesso.")
    } catch (error: any) {
      window.alert(error?.response?.data?.detail ?? "Nao foi possivel excluir as ferias.")
    }
  }

  const addRequest = async (payload: {
    matricula: string
    startDate: string
    daysRequested: number
    acquisitionPeriod: string
    requestFormFile?: File | null
  }) => {
    try {
      let createdRequestId: number | null = null
      if (payload.requestFormFile) {
        const formData = new FormData()
        formData.append("matricula", payload.matricula)
        formData.append("data_inicio", payload.startDate)
        formData.append("periodo_aquisitivo", payload.acquisitionPeriod)
        formData.append("dias", String(payload.daysRequested))
        formData.append("solicitante_matricula", user?.matricula ?? "")
        formData.append("solicitante_nome", user?.name ?? "")
        formData.append("arquivo", payload.requestFormFile)

        const response = await api.post<{ message?: string; requestId?: number }>(
          "/solicitacoes-com-requerimento",
          formData,
          {
            headers: {
              "Content-Type": "multipart/form-data",
            },
          },
        )
        createdRequestId = response.data.requestId ?? null
      } else {
        const response = await api.post<{ message?: string; requestId?: number }>("/solicitacoes", {
          matricula: payload.matricula,
          data_inicio: payload.startDate,
          periodo_aquisitivo: payload.acquisitionPeriod,
          dias: payload.daysRequested,
          solicitante_matricula: user?.matricula ?? "",
          solicitante_nome: user?.name ?? "",
        })
        createdRequestId = response.data.requestId ?? null
      }
      await refreshAll()
      return createdRequestId
    } catch (error: any) {
      window.alert(error?.response?.data?.detail ?? "Nao foi possivel salvar a solicitacao.")
      return null
    }
  }

  const handleLogin = async (matricula: string, senha: string) => {
    try {
      const response = await api.post<{ user: AuthUser }>("/auth/login", {
        matricula,
        senha,
      })
      if (response.data.user.mustChangePassword) {
        setFirstAccess({ matricula: response.data.user.matricula, senhaAtual: senha, user: response.data.user })
        setUser(null)
        window.localStorage.removeItem(STORAGE_KEY)
        return
      }

      setFirstAccess(null)
      setUser(response.data.user)
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(response.data.user))
    } catch (error: any) {
      window.alert(error?.response?.data?.detail ?? "Falha no login.")
    }
  }

  const handleChangeFirstAccessPassword = async (novaSenha: string) => {
    if (!firstAccess) {
      return
    }

    try {
      const response = await api.post<{ user: AuthUser }>("/auth/change-password", {
        matricula: firstAccess.matricula,
        senha_atual: firstAccess.senhaAtual,
        nova_senha: novaSenha,
      })
      setFirstAccess(null)
      setUser(response.data.user)
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(response.data.user))
    } catch (error: any) {
      window.alert(error?.response?.data?.detail ?? "Nao foi possivel alterar a senha.")
    }
  }

  const handleLogout = () => {
    setUser(null)
    setFirstAccess(null)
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

  const postSignedVacationNotice = async (requestId: number, file: File) => {
    const formData = new FormData()
    formData.append("arquivo", file)

    return api.post<{ message?: string }>(`/solicitacoes/${requestId}/formulario-assinado`, formData, {
      headers: {
        "Content-Type": "multipart/form-data",
      },
    })
  }

  const uploadSignedVacationNotice = async (requestId: number, file: File) => {
    try {
      const response = await postSignedVacationNotice(requestId, file)
      await refreshAll()
      window.alert(response.data.message ?? "Aviso de ferias assinado anexado com sucesso.")
    } catch (error: any) {
      window.alert(
        error?.response?.data?.detail ?? "Nao foi possivel anexar o aviso de ferias assinado.",
      )
      throw error
    }
  }

  const openSignedVacationNotice = (requestId: number) => {
    window.open(
      `/api/solicitacoes/${requestId}/formulario-assinado`,
      "_blank",
      "noopener,noreferrer",
    )
  }

  const openSignedVacationRequest = (requestId: number) => {
    window.open(
      `/api/solicitacoes/${requestId}/requerimento-assinado`,
      "_blank",
      "noopener,noreferrer",
    )
  }

  const exportVacationReport = (
    management = "Todas",
    filters: { employeeStatus?: string } = {},
  ) => {
    const params = new URLSearchParams()
    if (management && management !== "Todas") {
      params.set("gerencia", management)
    }
    if (filters.employeeStatus && filters.employeeStatus !== "todos") {
      params.set("status_funcionario", filters.employeeStatus)
    }
    if (user?.matricula) {
      params.set("viewer_matricula", user.matricula)
    }

    const suffix = params.toString()
    window.open(
      `/api/relatorios/ferias-em-gozo${suffix ? `?${suffix}` : ""}`,
      "_blank",
      "noopener,noreferrer",
    )
  }

  const postEditRequestDocument = async (requestId: number, file: File) => {
    const formData = new FormData()
    formData.append("arquivo", file)

    return api.post<{ message?: string }>(
      `/solicitacoes/${requestId}/requerimento-edicao`,
      formData,
      {
        headers: {
          "Content-Type": "multipart/form-data",
        },
      },
    )
  }

  const postEditSignedDocument = async (requestId: number, file: File) => {
    const formData = new FormData()
    formData.append("arquivo", file)

    return api.post<{ message?: string }>(`/solicitacoes/${requestId}/documento-edicao`, formData, {
      headers: {
        "Content-Type": "multipart/form-data",
      },
    })
  }

  const submitRequestEdit = async (payload: {
    requestId: number
    startDate: string
    daysRequested: number
    file: File
  }) => {
    try {
      await api.post<{ message?: string }>(`/solicitacoes/${payload.requestId}/edicao`, {
        data_inicio: payload.startDate,
        dias: payload.daysRequested,
      })
    } catch (error: any) {
      window.alert(error?.response?.data?.detail ?? "Nao foi possivel registrar a alteracao.")
      throw error
    }

    try {
      const response = await postEditRequestDocument(payload.requestId, payload.file)
      await refreshAll()
      window.alert(response.data.message ?? "Alteracao registrada e requerimento anexado com sucesso.")
    } catch (error: any) {
      await refreshAll()
      window.alert(
        `${
          error?.response?.data?.detail ?? "Nao foi possivel anexar o requerimento da alteracao."
        } A nova data e a nova quantidade ficaram salvas, aguardando o requerimento.`,
      )
      throw error
    }
  }

  const uploadEditDocument = async (requestId: number, file: File) => {
    try {
      const response = await postEditSignedDocument(requestId, file)
      await refreshAll()
      window.alert(response.data.message ?? "Requerimento assinado anexado com sucesso.")
    } catch (error: any) {
      window.alert(
        error?.response?.data?.detail ?? "Nao foi possivel anexar o requerimento assinado.",
      )
      throw error
    }
  }

  const openEditDocument = (requestId: number) => {
    window.open(
      `/api/solicitacoes/${requestId}/documento-edicao`,
      "_blank",
      "noopener,noreferrer",
    )
  }

  const reviewRequestEdit = async (
    id: number,
    status: "aprovado" | "reprovado",
    observation = "",
  ) => {
    try {
      const response = await api.post<{ message?: string }>(`/solicitacoes/${id}/edicao/status`, {
        status,
        observacao: observation,
        revisor_matricula: user?.matricula ?? "",
        revisor_nome: user?.name ?? "",
      })
      await refreshAll()
      window.alert(response.data.message ?? "Edicao validada com sucesso.")
    } catch (error: any) {
      window.alert(error?.response?.data?.detail ?? "Nao foi possivel validar a edicao.")
    }
  }

  const attestVacation = async (request: VacationRequest, enteredVacation: boolean) => {
    const confirmed = window.confirm(
      enteredVacation
        ? `Confirmar que ${request.employeeName} entrou em ferias?`
        : `Confirmar que ${request.employeeName} nao gozou as ferias? O saldo sera devolvido ao periodo aquisitivo.`,
    )
    if (!confirmed) {
      return
    }

    try {
      const response = await api.post<{ message?: string }>(`/solicitacoes/${request.id}/atesto`, {
        entrou_em_ferias: enteredVacation,
        observacao: enteredVacation ? "Servidor entrou em ferias." : "Servidor nao gozou as ferias.",
        revisor_matricula: user?.matricula ?? "",
        revisor_nome: user?.name ?? "",
      })
      await refreshAll()
      window.alert(response.data.message ?? "Atesto registrado com sucesso.")
    } catch (error: any) {
      window.alert(error?.response?.data?.detail ?? "Nao foi possivel registrar o atesto.")
    }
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
                    {nextNotification.type?.startsWith("aviso_gozo:") ? "Dar ciencia" : "Fechar"}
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
                     onSubmitEditRequest={submitRequestEdit}
                     onExportVacationReport={exportVacationReport}
                    />
                  }
                />
              <Route
                path="/funcionarios"
                element={
                  <Funcionarios
                    employees={employees}
                    managements={managements}
                    onExportVacationReport={exportVacationReport}
                  />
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
                          onSubmitEditRequest={submitRequestEdit}
                          onDeleteRequest={deleteRequest}
                          onPrintRequest={printApprovedRequest}
                          onUploadSignedForm={uploadSignedVacationNotice}
                          onOpenSignedForm={openSignedVacationNotice}
                          onOpenRequestForm={openSignedVacationRequest}
                          onUploadEditDocument={uploadEditDocument}
                          onOpenEditDocument={openEditDocument}
                          onReviewEdit={reviewRequestEdit}
                          onAttestVacation={attestVacation}
                          currentUserRoleKey={user.roleKey}
                          onExportVacationReport={exportVacationReport}
                        />
                      )
                    : <Navigate to="/" replace />
                }
              />
              <Route
                path="/administracao"
                element={
                  user.roleKey === "manager"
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
          <Route
            path="/login"
            element={
              firstAccess
                ? (
                    <FirstAccessPassword
                      matricula={firstAccess.matricula}
                      employeeName={firstAccess.user.name}
                      onChangePassword={handleChangeFirstAccessPassword}
                      onBackToLogin={() => setFirstAccess(null)}
                    />
                  )
                : <Login onLogin={handleLogin} />
            }
          />
          <Route path="*" element={<Navigate to="/login" replace />} />
        </Routes>
      )}
    </HashRouter>
  )
}

export default App
