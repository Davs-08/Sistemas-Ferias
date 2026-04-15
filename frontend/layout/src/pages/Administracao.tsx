import { useEffect, useState } from "react"
import ActionIcon from "../components/ActionIcon"
import type { AdminSummary, RoleDefinition } from "../data/vacationData"

type AdministracaoProps = {
  canManageEmployees: boolean
  canManageUsers: boolean
  loadSummary: () => Promise<AdminSummary>
  onSaveEmployee: (payload: {
    matricula: string
    nome: string
    cpf: string
    regime: string
    cargo: string
    funcao: string
    gerencia: string
    data_admissao: string
  }) => Promise<void>
  onUpdateEmployee: (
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
  ) => Promise<void>
  onDeleteEmployee: (matricula: string) => Promise<void>
  onSaveUser: (payload: {
    matricula: string
    senha: string
    role_key: string
    ativo: boolean
  }) => Promise<void>
  onDeleteUser: (matricula: string) => Promise<void>
  onSaveRole: (roleKey: string, payload: Omit<RoleDefinition, "key">) => Promise<void>
}

const Administracao = ({
  canManageEmployees,
  canManageUsers,
  loadSummary,
  onSaveEmployee,
  onUpdateEmployee,
  onDeleteEmployee,
  onSaveUser,
  onDeleteUser,
  onSaveRole,
}: AdministracaoProps) => {
  type FunctionRole =
    | "normal"
    | "gerente"
    | "diretor"
    | "secretaria_executiva"
    | "manager"

  const [summary, setSummary] = useState<AdminSummary | null>(null)
  const [employeeForm, setEmployeeForm] = useState({
    matricula: "",
    nome: "",
    cpf: "",
    regime: "",
    cargo: "",
    funcao: "normal" as FunctionRole,
    gerencia: "",
    data_admissao: "",
  })
  const [userForm, setUserForm] = useState({
    matricula: "",
    senha: "",
    role_key: "",
    ativo: true,
  })

  const refresh = async () => {
    setSummary(await loadSummary())
  }

  useEffect(() => {
    void refresh()
  }, [])

  if (!summary) {
    return <div className="loading-state">Carregando administracao...</div>
  }

  const selectedEligibleEmployee =
    summary.eligibleEmployees.find((employee) => employee.matricula === userForm.matricula) ?? null
  const allowedRoleKeys: FunctionRole[] = selectedEligibleEmployee
    ? [selectedEligibleEmployee.functionRole]
    : []

  return (
    <main className="page-shell">
      <section className="hero-panel compact">
        <div>
          <p className="eyebrow">Administracao</p>
          <h2 className="section-title">Cadastros, usuarios e funcoes</h2>
          <p className="section-copy">
            Gestao operacional completa, exclusiva do perfil manager.
          </p>
        </div>
      </section>

      {canManageEmployees ? (
        <section className="panel">
          <div className="panel-header">
            <div>
              <p className="eyebrow">Funcionarios</p>
              <h3>Cadastro e manutencao</h3>
            </div>
          </div>

          <form
            className="form-grid"
            onSubmit={async (event) => {
              event.preventDefault()
              await onSaveEmployee(employeeForm)
              setEmployeeForm({
                matricula: "",
                nome: "",
                cpf: "",
                regime: "",
                cargo: "",
                funcao: "normal",
                gerencia: "",
                data_admissao: "",
              })
              await refresh()
            }}
          >
            <label>
              <span>Matricula</span>
              <input
                value={employeeForm.matricula}
                onChange={(event) =>
                  setEmployeeForm((current) => ({ ...current, matricula: event.target.value }))
                }
                required
              />
            </label>
            <label>
              <span>Nome</span>
              <input
                value={employeeForm.nome}
                onChange={(event) =>
                  setEmployeeForm((current) => ({ ...current, nome: event.target.value }))
                }
                required
              />
            </label>
            <label>
              <span>CPF</span>
              <input
                value={employeeForm.cpf}
                onChange={(event) =>
                  setEmployeeForm((current) => ({ ...current, cpf: event.target.value }))
                }
              />
            </label>
            <label>
              <span>Regime</span>
              <input
                value={employeeForm.regime}
                onChange={(event) =>
                  setEmployeeForm((current) => ({ ...current, regime: event.target.value }))
                }
              />
            </label>
            <label>
              <span>Cargo</span>
              <input
                value={employeeForm.cargo}
                onChange={(event) =>
                  setEmployeeForm((current) => ({ ...current, cargo: event.target.value }))
                }
                required
              />
            </label>
            <label>
              <span>Funcao</span>
              <select
                value={employeeForm.funcao}
                onChange={(event) =>
                  setEmployeeForm((current) => ({
                    ...current,
                    funcao: event.target.value as FunctionRole,
                  }))
                }
                required
              >
                <option value="normal">Normal</option>
                <option value="gerente">Gerente</option>
                <option value="diretor">Diretor</option>
                <option value="secretaria_executiva">Secretaria Executiva</option>
                <option value="manager">Manager</option>
              </select>
            </label>
            <label>
              <span>Gerencia</span>
              <input
                value={employeeForm.gerencia}
                onChange={(event) =>
                  setEmployeeForm((current) => ({ ...current, gerencia: event.target.value }))
                }
                required
              />
            </label>
            <label>
              <span>Data de admissao</span>
              <input
                type="date"
                value={employeeForm.data_admissao}
                onChange={(event) =>
                  setEmployeeForm((current) => ({
                    ...current,
                    data_admissao: event.target.value,
                  }))
                }
                required
              />
            </label>

            <button type="submit" className="btn btn-primary">
              Salvar funcionario
            </button>
          </form>

          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Matricula</th>
                  <th>Nome</th>
                  <th>CPF</th>
                  <th>Regime</th>
                  <th>Cargo</th>
                  <th>Funcao</th>
                  <th>Gerencia</th>
                  <th>Acoes</th>
                </tr>
              </thead>
              <tbody>
                {summary.employees.map((employee) => (
                  <tr key={employee.matricula}>
                    <td>{employee.matricula}</td>
                    <td>{employee.name}</td>
                    <td>{employee.cpf ?? "-"}</td>
                    <td>{employee.regime ?? "-"}</td>
                    <td>{employee.role}</td>
                    <td>{employee.functionRole}</td>
                    <td>{employee.management}</td>
                    <td>
                      <button
                        type="button"
                        className="btn btn-primary btn-icon-only"
                        title="Editar"
                        aria-label="Editar"
                        onClick={async () => {
                          const gerencia = window.prompt(
                            `Informe a nova gerencia de ${employee.name}:`,
                            employee.management,
                          )

                          if (gerencia === null) {
                            return
                          }

                          const funcao = window.prompt(
                            `Informe a nova funcao de ${employee.name}:`,
                            employee.functionRole,
                          ) as FunctionRole | null

                          if (funcao === null) {
                            return
                          }

                          const normalizedFunction = funcao.trim() as FunctionRole
                          const allowedFunctions: FunctionRole[] = [
                            "normal",
                            "gerente",
                            "diretor",
                            "secretaria_executiva",
                            "manager",
                          ]

                          if (!allowedFunctions.includes(normalizedFunction)) {
                            window.alert("Funcao invalida.")
                            return
                          }

                          await onUpdateEmployee(employee.matricula, {
                            matricula: employee.matricula,
                            nome: employee.name,
                            cpf: employee.cpf ?? "",
                            regime: employee.regime ?? "",
                            cargo: employee.role,
                            funcao: normalizedFunction,
                            gerencia: gerencia.trim(),
                            data_admissao: employee.admissionDate ?? "",
                          })
                          await refresh()
                        }}
                      >
                        <ActionIcon name="edit" />
                      </button>
                      <button
                        type="button"
                        className="btn btn-secondary"
                        onClick={async () => {
                          const confirmed = window.confirm(
                            `Remover o funcionario ${employee.name}?`,
                          )
                          if (!confirmed) {
                            return
                          }
                          await onDeleteEmployee(employee.matricula)
                          await refresh()
                        }}
                      >
                        Remover
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      ) : null}

      {canManageUsers ? (
        <section className="panel">
          <div className="panel-header">
            <div>
              <p className="eyebrow">Usuarios</p>
              <h3>Acesso ao sistema</h3>
            </div>
          </div>

          <form
            className="form-grid"
            onSubmit={async (event) => {
              event.preventDefault()
              await onSaveUser(userForm)
              setUserForm({ matricula: "", senha: "", role_key: "", ativo: true })
              await refresh()
            }}
          >
            <label>
              <span>Funcionario elegivel</span>
              <select
                value={userForm.matricula}
                onChange={(event) =>
                  setUserForm((current) => ({
                    ...current,
                    matricula: event.target.value,
                    role_key:
                      summary.eligibleEmployees.find(
                        (employee) => employee.matricula === event.target.value,
                      )?.functionRole ?? "",
                  }))
                }
                required
              >
                <option value="">Selecione</option>
                {summary.eligibleEmployees.map((employee) => (
                  <option key={employee.matricula} value={employee.matricula}>
                    {employee.name} - {employee.functionRole}
                  </option>
                ))}
              </select>
            </label>

            <label>
              <span>Funcao do sistema</span>
              <select
                value={userForm.role_key}
                onChange={(event) =>
                  setUserForm((current) => ({ ...current, role_key: event.target.value }))
                }
                required
              >
                <option value="">Selecione</option>
                {summary.roles
                  .filter((role) => allowedRoleKeys.includes(role.key as FunctionRole))
                  .map((role) => (
                    <option key={role.key} value={role.key}>
                      {role.name}
                    </option>
                  ))}
              </select>
            </label>

            <label>
              <span>Senha</span>
              <input
                type="password"
                value={userForm.senha}
                onChange={(event) =>
                  setUserForm((current) => ({ ...current, senha: event.target.value }))
                }
                required
              />
            </label>

            <label className="toggle-field">
              <span>Usuario ativo</span>
              <input
                type="checkbox"
                checked={userForm.ativo}
                onChange={(event) =>
                  setUserForm((current) => ({ ...current, ativo: event.target.checked }))
                }
              />
            </label>

            <button type="submit" className="btn btn-primary">
              Salvar usuario
            </button>
          </form>

          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Matricula</th>
                  <th>Nome</th>
                  <th>Funcao</th>
                  <th>Status</th>
                  <th>Acoes</th>
                </tr>
              </thead>
              <tbody>
                {summary.users.map((user) => (
                  <tr key={user.matricula}>
                    <td>{user.matricula}</td>
                    <td>{user.name}</td>
                    <td>{user.roleName}</td>
                    <td>{user.ativo ? "Ativo" : "Inativo"}</td>
                    <td>
                      <button
                        type="button"
                        className="btn btn-secondary"
                        onClick={async () => {
                          const confirmed = window.confirm(`Remover o usuario ${user.name}?`)
                          if (!confirmed) {
                            return
                          }
                          await onDeleteUser(user.matricula)
                          await refresh()
                        }}
                      >
                        Remover
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      ) : null}

      {canManageUsers ? (
        <section className="panel">
          <div className="panel-header">
            <div>
              <p className="eyebrow">Funcoes</p>
              <h3>Niveis de acesso</h3>
            </div>
          </div>

          <div className="management-grid">
            {summary.roles.map((role) => (
              <form
                key={role.key}
                className="management-card role-card"
                onSubmit={async (event) => {
                  event.preventDefault()
                  const formData = new FormData(event.currentTarget)
                  await onSaveRole(role.key, {
                    name: String(formData.get("name") ?? role.name),
                    canRequest: formData.get("canRequest") === "on",
                    canApprove: formData.get("canApprove") === "on",
                    canManageEmployees: formData.get("canManageEmployees") === "on",
                    canManageUsers: formData.get("canManageUsers") === "on",
                  })
                  await refresh()
                }}
              >
                <strong>{role.name}</strong>
                <label>
                  <span>Nome</span>
                  <input name="name" defaultValue={role.name} />
                </label>
                <label className="toggle-field">
                  <span>Pode solicitar</span>
                  <input name="canRequest" type="checkbox" defaultChecked={role.canRequest} />
                </label>
                <label className="toggle-field">
                  <span>Pode aprovar</span>
                  <input name="canApprove" type="checkbox" defaultChecked={role.canApprove} />
                </label>
                <label className="toggle-field">
                  <span>Gerir funcionarios</span>
                  <input
                    name="canManageEmployees"
                    type="checkbox"
                    defaultChecked={role.canManageEmployees}
                  />
                </label>
                <label className="toggle-field">
                  <span>Gerir usuarios</span>
                  <input
                    name="canManageUsers"
                    type="checkbox"
                    defaultChecked={role.canManageUsers}
                  />
                </label>
                <button type="submit" className="btn btn-primary">
                  Salvar funcao
                </button>
              </form>
            ))}
          </div>
        </section>
      ) : null}
    </main>
  )
}

export default Administracao
