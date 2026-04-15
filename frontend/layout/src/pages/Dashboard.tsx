import { useMemo, useState } from "react"
import ActionIcon from "../components/ActionIcon"
import type { Employee, RequestStatus, VacationRequest } from "../data/vacationData"
import { formatDateDisplay } from "../utils/date"

type DashboardProps = {
  employees: Employee[]
  requests: VacationRequest[]
  managements: string[]
  onUpdateStatus: (id: number, status: RequestStatus, observation?: string) => void
  onEditRequest: (request: VacationRequest) => Promise<void>
}

const Dashboard = ({
  employees,
  requests,
  managements,
  onUpdateStatus,
  onEditRequest,
}: DashboardProps) => {
  const [selectedManagement, setSelectedManagement] = useState<string>("Todas")
  const [activeShortcut, setActiveShortcut] = useState<
    "onVacation" | "pendingRequests" | "upcoming" | "planned" | null
  >(null)
  const [selectedMonth, setSelectedMonth] = useState<string>("todos")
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
    ["pendente", "em_validacao"].includes(request.status),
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
        title: "Solicitacoes pendentes",
        emptyMessage: "Nenhuma solicitacao pendente nesta gerencia.",
        items: pendingRequests.map((request) => ({
          id: String(request.id),
          primary: request.employeeName,
          secondary: `${request.management} - ${request.daysRequested} dias`,
          meta: `${formatDateDisplay(request.startDate)} ate ${formatDateDisplay(request.endDate)}`,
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
            ? `${formatDateDisplay(employee.plannedVacation.startDate)} ate ${formatDateDisplay(employee.plannedVacation.endDate)}`
            : "Programacao nao informada",
        })),
      }
    }

    return null
  }, [activeShortcut, onVacationByMonth, pendingRequests, planned, upcoming])

  const handleRejectRequest = async (request: VacationRequest) => {
    const confirmed = window.confirm(
      `Deseja mesmo reprovar a solicitacao de ${request.employeeName}?`,
    )

    if (!confirmed) {
      return
    }

    const observation = window.prompt(
      "Informe a observacao da reprovacao:",
      "",
    )

    if (observation === null) {
      return
    }

    await onUpdateStatus(request.id, "reprovado", observation)
  }

  const toggleManagement = (management: string) => {
    setCollapsedManagements((current) => ({
      ...current,
      [management]: !current[management],
    }))
  }

  return (
    <main className="page-shell">
      <section className="hero-panel">
        <div>
          <p className="eyebrow">Painel geral</p>
          <h2 className="section-title">Filtre a gerencia que quer consultar</h2>
        </div>

        <label className="filter-box">
          <span>Gerencia</span>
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
      </section>

      <section className="stats-grid stats-grid-dashboard">
        <button
          type="button"
          className={`stat-card stat-card-button mint ${activeShortcut === "onVacation" ? "stat-card-active" : ""}`}
          onClick={() =>
            setActiveShortcut((current) => (current === "onVacation" ? null : "onVacation"))
          }
        >
          <span className="stat-label">Em ferias</span>
          <strong className="stat-value">{onVacation.length}</strong>
          <p className="stat-copy">Funcionarios em gozo de ferias.</p>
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
          <span className="stat-label">Aguardando aprovacao</span>
          <strong className="stat-value">{pendingRequests.length}</strong>
          <p className="stat-copy">Solicitacoes e documentos aguardando validacao.</p>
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
          <p className="stat-copy">Ferias aprovadas e futuras.</p>
        </button>

        <button
          type="button"
          className={`stat-card stat-card-button sand ${activeShortcut === "planned" ? "stat-card-active" : ""}`}
          onClick={() =>
            setActiveShortcut((current) => (current === "planned" ? null : "planned"))
          }
        >
          <span className="stat-label">Programacao anual</span>
          <strong className="stat-value">{planned.length}</strong>
          <p className="stat-copy">Programado anteriormente para comparacao.</p>
        </button>
      </section>

      {shortcutContent ? (
        <section className="panel">
          <div className="panel-header">
            <div>
              <p className="eyebrow">Descricao</p>
              <h3>{shortcutContent.title}</h3>
            </div>
          </div>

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
        </section>
      ) : null}

      <section className="content-grid">
        <article className="panel">
          <div className="panel-header">
            <div>
              <p className="eyebrow">Fila</p>
              <h3>Pedidos para aprovar ou reprovar</h3>
            </div>
          </div>

          <div className="request-stack">
            {pendingRequests.length === 0 ? (
              <p className="empty-state">Nao ha solicitacoes pendentes nesta gerencia.</p>
            ) : (
              pendingRequests.map((request) => (
                <div key={request.id} className="request-card">
                  <div>
                    <div className="request-card-head">
                      <div className="request-title-row">
                        <strong>{request.employeeName}</strong>
                        <span className="pill pill-pending">Pendente</span>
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
                            onClick={() => void onEditRequest(request)}
                          >
                            <span className="options-item-content">
                              <ActionIcon name="edit" />
                              <span>Editar</span>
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
                  </div>

                  <div className="action-row">
                    <button
                      type="button"
                      className="btn btn-approve btn-icon-only"
                      title="Aprovar"
                      aria-label="Aprovar"
                      onClick={() => onUpdateStatus(request.id, "aprovado")}
                    >
                      <ActionIcon name="approve" />
                    </button>
                    <button
                      type="button"
                      className="btn btn-reject btn-icon-only"
                      title="Reprovar"
                      aria-label="Reprovar"
                      onClick={() => void handleRejectRequest(request)}
                    >
                      <ActionIcon name="reject" />
                    </button>
                  </div>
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
                          <p className="management-planning">
                            Programacao anual: {formatDateDisplay(employee.plannedVacation.startDate)} ate{" "}
                            {formatDateDisplay(employee.plannedVacation.endDate)}
                          </p>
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
