import { useMemo, useState } from "react"
import type { Employee } from "../data/vacationData"
import { formatDateDisplay } from "../utils/date"

type FuncionariosProps = {
  employees: Employee[]
  managements: string[]
  onExportVacationReport: (
    management?: string,
    filters?: { employeeStatus?: string },
  ) => void
}

const getStatusClassName = (status: Employee["status"]) => {
  if (status === "Em ferias") {
    return "pill pill-em-ferias"
  }

  if (status === "Programado") {
    return "pill pill-programado"
  }

  return "pill pill-neutral"
}

const getStatusTooltip = (employee: Employee) => {
  if (employee.currentVacation) {
    return `Inicio: ${formatDateDisplay(employee.currentVacation.startDate)} | Fim: ${formatDateDisplay(employee.currentVacation.endDate)}`
  }

  if (employee.nextVacation) {
    return `Inicio: ${formatDateDisplay(employee.nextVacation.startDate)} | Fim: ${formatDateDisplay(employee.nextVacation.endDate)}`
  }

  return employee.statusNote ?? ""
}

const Funcionarios = ({
  employees,
  managements,
  onExportVacationReport,
}: FuncionariosProps) => {
  const [selectedManagement, setSelectedManagement] = useState<string>("Todas")
  const [selectedStatus, setSelectedStatus] = useState<"todos" | Employee["status"]>("todos")

  const visibleEmployees = useMemo(
    () =>
      employees
        .filter((employee) =>
          selectedManagement === "Todas" ? true : employee.management === selectedManagement,
        )
        .filter((employee) =>
          selectedStatus === "todos" ? true : employee.status === selectedStatus,
        ),
    [employees, selectedManagement, selectedStatus],
  )

  return (
    <main className="page-shell">
      <section className="hero-panel compact">
        <div>
          <p className="eyebrow">Cadastro operacional</p>
          <h2 className="section-title">Gestão de funcionários</h2>
          <p className="section-copy">
            Consulte status, saldo e alocação por gerência.
          </p>
        </div>

        <div className="employees-filters">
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

          <label className="filter-box">
            <span>Status</span>
            <select
              value={selectedStatus}
              onChange={(event) =>
                setSelectedStatus(event.target.value as "todos" | Employee["status"])
              }
            >
              <option value="todos">Todos</option>
              <option value="Disponivel">Disponivel</option>
              <option value="Indisponivel">Indisponivel</option>
              <option value="Em ferias">Em ferias</option>
              <option value="Programado">Programado</option>
            </select>
          </label>

          <button
            type="button"
            className="btn btn-secondary"
            onClick={() =>
              onExportVacationReport(selectedManagement, {
                employeeStatus: selectedStatus,
              })
            }
          >
            Exportar relatorio Excel
          </button>
        </div>
      </section>

      <section className="panel">
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Funcionário</th>
                <th>Cargo</th>
                <th>Gerência</th>
                <th>Status</th>
                <th>Periodos em aberto</th>
                <th>Saldo</th>
              </tr>
            </thead>

            <tbody>
              {visibleEmployees.map((employee) => (
                <tr key={employee.matricula}>
                  <td>{employee.name}</td>
                  <td>{employee.role}</td>
                  <td>{employee.management}</td>
                  <td>
                    <span className="status-tooltip">
                      <span className={getStatusClassName(employee.status)}>
                        {employee.status}
                      </span>
                      {getStatusTooltip(employee) ? (
                        <span className="status-tooltip-bubble">
                          {getStatusTooltip(employee)}
                        </span>
                      ) : null}
                    </span>
                  </td>
                  <td>
                    <span
                      className={
                        (employee.openAcquisitionPeriodsCount ?? 0) > 1
                          ? "pill pill-pendente"
                          : "pill pill-neutral"
                      }
                    >
                      {employee.openAcquisitionPeriodsCount ?? 0}
                    </span>
                  </td>
                  <td>{employee.balance} dias</td>
                </tr>
              ))}
              {visibleEmployees.length === 0 ? (
                <tr>
                  <td colSpan={6}>
                    <p className="empty-state">
                      Nenhum funcionário encontrado com os filtros selecionados.
                    </p>
                  </td>
                </tr>
              ) : null}
            </tbody>
          </table>
        </div>
      </section>
    </main>
  )
}

export default Funcionarios
