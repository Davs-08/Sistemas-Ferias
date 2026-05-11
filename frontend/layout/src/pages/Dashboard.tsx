import { useMemo, useState } from "react"
import ActionIcon from "../components/ActionIcon"
import EditVacationInlineForm from "../components/EditVacationInlineForm"
import type { Employee, VacationRequest } from "../data/vacationData"
import { formatDateDisplay, formatMonthYearDisplay } from "../utils/date"

type DashboardProps = {
  employees: Employee[]
  requests: VacationRequest[]
  managements: string[]
  onSubmitEditRequest: (payload: {
    requestId: number
    startDate: string
    daysRequested: number
    file: File
  }) => Promise<void>
  onExportVacationReport: (management?: string) => void
}

const Dashboard = ({
  employees,
  requests,
  managements,
  onSubmitEditRequest,
  onExportVacationReport,
}: DashboardProps) => {
  const [selectedManagement, setSelectedManagement] = useState<string>("Todas")
  const [activeShortcut, setActiveShortcut] = useState<
    "onVacation" | "pendingRequests" | "upcoming" | "planned" | null
  >(null)
  const [selectedMonth, setSelectedMonth] = useState<string>("todos")
  const [editingRequestId, setEditingRequestId] = useState<number | null>(null)
  const [collapsedManagements, setCollapsedManagements] = useState<Record<string, boolean>>(
    () =>
      employees.reduce<Record<string, boolean>>((acc, employee) => {
        acc[employee.management] = true
        return acc
      }, {}),
  )

  const filteredEmployees = useMemo(
    () =>
      employees.filter((employee) =>
        selectedManagement === "Todas" ? true : employee.management === selectedManagement,
      ),
    [employees, selectedManagement],
  )

  const visibleEmployeeIds = useMemo(
    () => new Set(filteredEmployees.map((employee) => employee.matricula)),
    [filteredEmployees],
  )

  const filteredRequests = useMemo(
    () => requests.filter((request) => visibleEmployeeIds.has(request.matricula)),
    [requests, visibleEmployeeIds],
  )

  const pendingRequests = filteredRequests.filter((request) =>
    ["pendente_requerimento", "pendente_assinatura", "em_validacao"].includes(request.editStatus ?? ""),
  )
  const onVacation = filteredEmployees.filter((employee) => employee.status === "Em ferias")
  const upcoming = filteredEmployees.filter((employee) => employee.status === "Programado")
  const planned = filteredEmployees.filter((employee) => employee.plannedVacation)

  const onVacationByMonth = onVacation.filter((employee) => {
    if (selectedMonth === "todos" || !employee.currentVacation) {
      return true
    }

    const startMonth = employee.currentVacation.startDate.slice(5, 7)
    const endMonth = employee.currentVacation.endDate.slice(5, 7)
    return startMonth === selectedMonth || endMonth === selectedMonth
  })

  const grouped = filteredEmployees.reduce<Record<string, Employee[]>>((acc, employee) => {
    acc[employee.management] = [...(acc[employee.management] ?? []), employee]
    return acc
  }, {})

  const shortcutContent = useMemo(() => {
    if (activeShortcut === "onVacation") {
      return {
        title: "Funcionarios em ferias",
        emptyMessage: "Nenhum funcionario em ferias no momento.",
        items: onVacationByMonth.map((employee) => ({
          id: employee.matricula,
          primary: employee.name,
          secondary: `${employee.management} - ${employee.role}`,
          meta: employee.currentVacation
            ? `${formatDateDisplay(employee.currentVacation.startDate)} ate ${formatDateDisplay(employee.currentVacation.endDate)}`
            : "Periodo em atualizacao",
        })),
      }
    }

    if (activeShortcut === "pendingRequests") {
      return {
        title: "Alteracoes pendentes",
        emptyMessage: "Nenhuma alteracao pendente nesta gerencia.",
        items: pendingRequests.map((request) => ({
          id: String(request.id),
          primary: request.employeeName,
          secondary: `${request.management} - ${request.daysRequested} dias`,
          meta: request.editRequestedStartDate
            ? `Nova previsao: ${formatDateDisplay(request.editRequestedStartDate)}${request.editRequestedDays ? ` (${request.editRequestedDays} dias)` : ""}`
            : `${formatDateDisplay(request.startDate)} ate ${formatDateDisplay(request.endDate)}`,
        })),
      }
    }

    if (activeShortcut === "upcoming") {
      return {
        title: "Proximas entradas em ferias",
        emptyMessage: "Nenhuma entrada programada no momento.",
        items: upcoming.map((employee) => ({
          id: employee.matricula,
          primary: employee.name,
          secondary: `${employee.management} - ${employee.role}`,
          meta: employee.nextVacation
            ? `${formatDateDisplay(employee.nextVacation.startDate)} ate ${formatDateDisplay(employee.nextVacation.endDate)}`
            : "Data ainda nao definida",
        })),
      }
    }

    if (activeShortcut === "planned") {
      return {
        title: "Programacao anual",
        emptyMessage: "Nenhuma programacao anual cadastrada ainda.",
        items: planned.map((employee) => ({
          id: employee.matricula,
          primary: employee.name,
          secondary: `${employee.management} - ${employee.role}`,
          meta: employee.plannedVacation
            ? employee.plannedVacation.acquisitionPeriod ||
              `${formatDateDisplay(employee.plannedVacation.startDate)} ate ${formatDateDisplay(employee.plannedVacation.endDate)}`
            : "Programacao nao informada",
        })),
      }
    }

    return null
  }, [activeShortcut, onVacationByMonth, pendingRequests, planned, upcoming])

  const toggleManagement = (management: string) => {
    setCollapsedManagements((current) => ({
      ...current,
      [management]: !current[management],
    }))
  }

  const handleSubmitEdit = async (payload: {
    requestId: number
    startDate: string
    daysRequested: number
    file: File
  }) => {
    await onSubmitEditRequest(payload)
    setEditingRequestId(null)
  }

  const isPlannedShortcut = activeShortcut === "planned"

  return (
    <main className="page-shell">
      <section className="hero-panel">
        <div>
          <p className="eyebrow">Painel Geral</p>
          <h2 className="section-title">Filtre a gerência que quer consultar</h2>
        </div>

        <div className="approvals-filters">
          <label className="filter-box">
            <span>Gerência</span>
            <select
              value={selectedManagement}
              onChange={(event) => setSelectedManagement(event.target.value)}
            >
              {managements.map((management) => (
                <option key={management} value={management}>
                  {management}
                </option>
              ))}
            </select>
          </label>

          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => onExportVacationReport(selectedManagement)}
          >
            Exportar relatório em Excel
          </button>
        </div>
      </section>

      <section className="stats-grid stats-grid-dashboard">
        <button
          type="button"
          className={`stat-card stat-card-button mint ${activeShortcut === "onVacation" ? "stat-card-active" : ""}`}
          onClick={() =>
            setActiveShortcut((current) => (current === "onVacation" ? null : "onVacation"))
          }
        >
          <span className="stat-label">Em férias</span>
          <strong className="stat-value">{onVacation.length}</strong>
          <p className="stat-copy">Funcionarios em gozo de férias.</p>
        </button>

        <button
          type="button"
          className={`stat-card stat-card-button coral ${activeShortcut === "pendingRequests" ? "stat-card-active" : ""}`}
          onClick={() =>
            setActiveShortcut((current) =>
              current === "pendingRequests" ? null : "pendingRequests",
            )
          }
        >
          <span className="stat-label">Edicoes pendentes</span>
          <strong className="stat-value">{pendingRequests.length}</strong>
          <p className="stat-copy">Alterações de data aguardando anexo ou validação.</p>
        </button>

        <button
          type="button"
          className={`stat-card stat-card-button sky ${activeShortcut === "upcoming" ? "stat-card-active" : ""}`}
          onClick={() =>
            setActiveShortcut((current) => (current === "upcoming" ? null : "upcoming"))
          }
        >
          <span className="stat-label">Entram em breve</span>
          <strong className="stat-value">{upcoming.length}</strong>
          <p className="stat-copy">Férias aprovadas e futuras.</p>
        </button>

        <button
          type="button"
          className={`stat-card stat-card-button sand ${activeShortcut === "planned" ? "stat-card-active" : ""}`}
          onClick={() =>
            setActiveShortcut((current) => (current === "planned" ? null : "planned"))
          }
        >
          <span className="stat-label">Programação anual</span>
          <strong className="stat-value">{planned.length}</strong>
          <p className="stat-copy">Programado anteriormente para comparação.</p>
        </button>
      </section>

      {shortcutContent ? (
        <section className="panel">
          <div className="panel-header">
            <div>
              <p className="eyebrow">Descrição</p>
              <h3>{shortcutContent.title}</h3>
            </div>
          </div>

          {isPlannedShortcut ? (
            planned.length === 0 ? (
              <p className="empty-state">{shortcutContent.emptyMessage}</p>
            ) : (
              <div className="table-wrap shortcut-table-wrap">
                <table className="data-table shortcut-data-table">
                  <thead>
                    <tr>
                      <th>Funcionário</th>
                      <th>Gerência</th>
                      <th>Período aquisitivo</th>
                      <th>Início do periodo</th>
                      <th>Fim do período</th>
                      <th>Vencimento do períoodo</th>
                      <th>Início previsto</th>
                    </tr>
                  </thead>
                  <tbody>
                    {planned.map((employee) => (
                      <tr key={employee.matricula}>
                        <td>
                          <strong>{employee.name}</strong>
                          <p className="table-note">{employee.role}</p>
                        </td>
                        <td>{employee.management}</td>
                        <td>{employee.plannedVacation?.acquisitionPeriod || "--"}</td>
                        <td>{formatDateDisplay(employee.plannedVacation?.startDate)}</td>
                        <td>{formatDateDisplay(employee.plannedVacation?.endDate)}</td>
                        <td>{formatDateDisplay(employee.plannedVacation?.expiryDate)}</td>
                        <td>{formatMonthYearDisplay(employee.plannedVacation?.gozoStartDate)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )
          ) : (
            <div className="shortcut-list">
              {shortcutContent.items.length === 0 ? (
                <p className="empty-state">{shortcutContent.emptyMessage}</p>
              ) : (
                shortcutContent.items.map((item) => (
                  <div key={item.id} className="shortcut-item">
                    <div>
                      <strong>{item.primary}</strong>
                      <p>{item.secondary}</p>
                    </div>
                    <span className="shortcut-meta">{item.meta}</span>
                  </div>
                ))
              )}
            </div>
          )}
        </section>
      ) : null}

      <section className="content-grid">
        <article className="panel">
          <div className="panel-header">
            <div>
              <p className="eyebrow">Fila</p>
              <h3>Alteracoes que exigem atencao</h3>
            </div>
          </div>

          <div className="request-stack">
            {pendingRequests.length === 0 ? (
              <p className="empty-state">Nao ha alteracoes pendentes nesta gerencia.</p>
            ) : (
              pendingRequests.map((request) => (
                <div key={request.id} className="request-card">
                  <div>
                    <div className="request-card-head">
                      <div className="request-title-row">
                        <strong>{request.employeeName}</strong>
                        <span className="pill pill-pending">
                          {request.editStatus === "em_validacao"
                            ? "Em validacao"
                            : request.editStatus === "pendente_assinatura"
                              ? "Aguardando assinatura"
                              : "Aguardando requerimento"}
                        </span>
                      </div>
                      <details className="options-menu">
                        <summary
                          className="options-trigger"
                          aria-label={`Opcoes da solicitacao de ${request.employeeName}`}
                        >
                          ...
                        </summary>
                        <div className="options-dropdown">
                          <button
                            type="button"
                            className="options-item"
                            onClick={() => setEditingRequestId(request.id)}
                            disabled={request.editStatus === "em_validacao"}
                          >
                            <span className="options-item-content">
                              <ActionIcon name="edit" />
                              <span>Editar data</span>
                            </span>
                          </button>
                        </div>
                      </details>
                    </div>
                    <p className="muted">{request.role} - {request.management}</p>
                    <p className="muted">
                      {formatDateDisplay(request.startDate)} ate{" "}
                      {formatDateDisplay(request.endDate)} - {request.daysRequested} dias
                    </p>
                    <p className="muted">
                      Periodo aquisitivo: {request.acquisitionPeriod}
                    </p>
                    {request.editRequestedStartDate ? (
                      <p className="warning-text">
                        Nova previsao solicitada: {formatDateDisplay(request.editRequestedStartDate)}
                        {request.editRequestedEndDate
                          ? ` ate ${formatDateDisplay(request.editRequestedEndDate)}`
                          : ""}
                        {request.editRequestedDays ? ` (${request.editRequestedDays} dias)` : ""}
                      </p>
                    ) : null}
                    {request.hasEditRequest && !request.hasEditDocument ? (
                      <p className="muted">
                        Requerimento inicial ja anexado. Falta a versao assinada pela gerencia.
                      </p>
                    ) : null}
                  </div>

                  <div className="action-row">
                    <button
                      type="button"
                      className="btn btn-secondary btn-icon-only"
                      title="Editar alteracao"
                      aria-label="Editar alteracao"
                      onClick={() => setEditingRequestId(request.id)}
                      disabled={request.editStatus === "em_validacao"}
                    >
                      <ActionIcon name="edit" />
                    </button>
                  </div>

                  {editingRequestId === request.id ? (
                    <EditVacationInlineForm
                      request={request}
                      onCancel={() => setEditingRequestId(null)}
                      onSubmitEdit={handleSubmitEdit}
                    />
                  ) : null}
                </div>
              ))
            )}
          </div>
        </article>

        <article className="panel">
          <div className="panel-header">
            <div>
              <p className="eyebrow">Presenca</p>
              <h3>Quem esta de ferias</h3>
            </div>
            <label className="filter-box filter-box-compact">
              <span>Mes</span>
              <select
                value={selectedMonth}
                onChange={(event) => setSelectedMonth(event.target.value)}
              >
                <option value="todos">Todos</option>
                <option value="01">Janeiro</option>
                <option value="02">Fevereiro</option>
                <option value="03">Marco</option>
                <option value="04">Abril</option>
                <option value="05">Maio</option>
                <option value="06">Junho</option>
                <option value="07">Julho</option>
                <option value="08">Agosto</option>
                <option value="09">Setembro</option>
                <option value="10">Outubro</option>
                <option value="11">Novembro</option>
                <option value="12">Dezembro</option>
              </select>
            </label>
          </div>

          <div className="timeline-grid">
            <div>
              <h4 className="mini-title">Em ferias</h4>
              <div className="presence-list">
                {onVacationByMonth.length === 0 ? (
                  <p className="empty-state">Nenhum funcionario em ferias.</p>
                ) : (
                  onVacationByMonth.map((employee) => (
                    <div key={employee.matricula} className="presence-item">
                      <div>
                        <strong>{employee.name}</strong>
                        <p>{employee.management}</p>
                      </div>
                      <span className="presence-period">
                        {employee.currentVacation
                          ? `${formatDateDisplay(employee.currentVacation.startDate)} ate ${formatDateDisplay(employee.currentVacation.endDate)}`
                          : "Periodo em atualizacao"}
                      </span>
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>
        </article>
      </section>

      <section className="panel">
        <div className="panel-header">
          <div>
            <p className="eyebrow">Separacao por gerencia</p>
          </div>
        </div>

        <div className="management-grid">
          {Object.entries(grouped).map(([management, team]) => (
            <article key={management} className="management-card">
              <div className="management-head">
                <div className="management-summary">
                  <strong>{management}</strong>
                  <span>{team.length} pessoas</span>
                </div>
                <button
                  type="button"
                  className="management-toggle"
                  onClick={() => toggleManagement(management)}
                  aria-expanded={!collapsedManagements[management]}
                  aria-label={
                    collapsedManagements[management]
                      ? `Exibir funcionarios da gerencia ${management}`
                      : `Ocultar funcionarios da gerencia ${management}`
                  }
                >
                  <span
                    className={`management-toggle-icon ${collapsedManagements[management] ? "is-collapsed" : ""}`}
                  >
                    ▾
                  </span>
                </button>
              </div>

              {!collapsedManagements[management]
                ? team.map((employee) => (
                    <div key={employee.matricula} className="employee-row">
                      <div>
                        <strong>{employee.name}</strong>
                        <p>{employee.role}</p>
                        {employee.plannedVacation ? (
                          <>
                            <p className="management-planning">
                              Periodo aquisitivo: {employee.plannedVacation.acquisitionPeriod || "--"} (
                              {formatDateDisplay(employee.plannedVacation.startDate)} ate{" "}
                              {formatDateDisplay(employee.plannedVacation.endDate)})
                            </p>
                            <p className="management-planning">
                              Mes previsto de inicio: {formatMonthYearDisplay(employee.plannedVacation.gozoStartDate)}
                            </p>
                          </>
                        ) : (
                          <p className="management-planning muted">Programacao anual nao cadastrada.</p>
                        )}
                        {employee.nextVacation ? (
                          <p className="management-planning">
                            Aprovado no sistema: {formatDateDisplay(employee.nextVacation.startDate)} ate{" "}
                            {formatDateDisplay(employee.nextVacation.endDate)}
                          </p>
                        ) : null}
                      </div>

                      <div className="employee-meta">
                        <span className="pill pill-neutral">{employee.status}</span>
                        <span>{employee.balance} dias de saldo</span>
                      </div>
                    </div>
                  ))
                : null}
            </article>
          ))}
        </div>
      </section>
    </main>
  )
}

export default Dashboard
