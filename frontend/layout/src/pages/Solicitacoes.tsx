import { useEffect, useMemo, useState } from "react"
import { api } from "../../services/api"
import ActionIcon from "../components/ActionIcon"
import type { Employee, VacationRequest } from "../data/vacationData"
import { formatDateDisplay } from "../utils/date"

type SolicitacoesProps = {
  employees: Employee[]
  requests: VacationRequest[]
  managements: string[]
  onSubmitRequest: (payload: {
    matricula: string
    startDate: string
    daysRequested: number
    acquisitionPeriod: string
  }) => Promise<void>
  onEditRequest: (request: VacationRequest) => Promise<void>
  onPrintRequest: (requestId: number) => void
  onUploadSignedForm: (requestId: number, file: File) => Promise<void>
  onOpenSignedForm: (requestId: number) => void
  currentUserMatricula: string
}

const Solicitacoes = ({
  employees,
  requests,
  managements,
  onSubmitRequest,
  onEditRequest,
  onPrintRequest,
  onUploadSignedForm,
  onOpenSignedForm,
  currentUserMatricula,
}: SolicitacoesProps) => {
  const [selectedManagement, setSelectedManagement] = useState<string>("Todas")

  const selectableEmployees = useMemo(() => {
    if (selectedManagement === "Todas") {
      return employees
    }

    return employees.filter(
      (employee) => employee.management === selectedManagement,
    )
  }, [employees, selectedManagement])

  const [form, setForm] = useState({
    matricula: selectableEmployees[0]?.matricula ?? "",
    startDate: "",
    daysRequested: 10,
    acquisitionPeriod: selectableEmployees[0]?.availableAcquisitionPeriods[0] ?? "",
  })

  const selectedEmployee = useMemo(
    () => selectableEmployees.find((employee) => employee.matricula === form.matricula) ?? null,
    [form.matricula, selectableEmployees],
  )

  const [dynamicPeriodOptions, setDynamicPeriodOptions] = useState<string[]>([])
  const [periodLoadError, setPeriodLoadError] = useState("")

  const employeeBlockedReason = selectedEmployee?.hasPendingRequest
    ? selectedEmployee.requestBlockedReason ?? ""
    : !selectedEmployee?.admissionDate
      ? selectedEmployee?.requestBlockedReason ?? ""
      : ""
  const blockedReason = periodLoadError || employeeBlockedReason
  const periodOptions = form.startDate
    ? dynamicPeriodOptions
    : selectedEmployee?.availableAcquisitionPeriods ?? []

  const sortedRequests = useMemo(() => {
    const priorityByStatus = {
      pendente: 0,
      solicitado: 1,
      em_validacao: 2,
      aprovado: 3,
      reprovado: 4,
      finalizado: 5,
    } as const

    return requests
      .filter((request) =>
        request.requesterMatricula
          ? request.requesterMatricula === currentUserMatricula
          : true,
      )
      .sort((first, second) => {
        const statusDifference =
          priorityByStatus[first.status] - priorityByStatus[second.status]

        if (statusDifference !== 0) {
          return statusDifference
        }

        return (first.startDate ?? "").localeCompare(second.startDate ?? "")
      })
  }, [currentUserMatricula, requests])

  useEffect(() => {
    if (!selectableEmployees.length) {
      return
    }

    const selectedStillVisible = selectableEmployees.some(
      (employee) => employee.matricula === form.matricula,
    )

    if (!selectedStillVisible) {
      const nextEmployee = selectableEmployees[0]
      setForm((current) => ({
        ...current,
        matricula: nextEmployee.matricula,
        acquisitionPeriod: nextEmployee.availableAcquisitionPeriods[0] ?? "",
      }))
    }
  }, [form.matricula, selectableEmployees])

  useEffect(() => {
    if (!selectedEmployee) {
      return
    }

    const currentPeriodStillValid = selectedEmployee.availableAcquisitionPeriods.includes(
      form.acquisitionPeriod,
    )

    if (!currentPeriodStillValid) {
      setForm((current) => ({
        ...current,
        acquisitionPeriod: selectedEmployee.availableAcquisitionPeriods[0] ?? "",
      }))
    }
  }, [form.acquisitionPeriod, selectedEmployee])

  useEffect(() => {
    if (!selectedEmployee || !form.startDate) {
      setDynamicPeriodOptions([])
      setPeriodLoadError("")
      return
    }

    let cancelled = false

    const loadPeriods = async () => {
      try {
        const response = await api.get<{
          availablePeriods: string[]
          blockedReason: string
        }>(`/funcionarios/${selectedEmployee.matricula}/periodos-disponiveis`, {
          params: { data_inicio: form.startDate },
        })

        if (cancelled) {
          return
        }

        setDynamicPeriodOptions(response.data.availablePeriods)
        setPeriodLoadError(response.data.blockedReason)
      } catch (error: any) {
        if (cancelled) {
          return
        }

        setDynamicPeriodOptions([])
        setPeriodLoadError(
          error?.response?.data?.detail ?? "Nao foi possivel carregar os periodos aquisitivos.",
        )
      }
    }

    void loadPeriods()

    return () => {
      cancelled = true
    }
  }, [form.startDate, selectedEmployee])

  const handleSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault()

    if (!form.matricula || !form.startDate || !form.acquisitionPeriod || blockedReason) {
      return
    }

    await onSubmitRequest(form)
    setForm((current) => ({
      ...current,
      startDate: "",
    }))
  }

  const handleSignedFormSelection = async (
    request: VacationRequest,
    event: React.ChangeEvent<HTMLInputElement>,
  ) => {
    const file = event.target.files?.[0]
    event.target.value = ""

    if (!file) {
      return
    }

    await onUploadSignedForm(request.id, file)
  }

  return (
    <main className="page-shell">
      <section className="content-grid">
        <article className="panel">
          <div className="panel-header">
            <div>
              <p className="eyebrow">Nova Solicitacao</p>
              <h3>Registrar pedido de ferias</h3>
            </div>
          </div>

          <form className="form-grid" onSubmit={handleSubmit}>
            <label>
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

            <label>
              <span>Funcionario</span>
              <select
                value={form.matricula}
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    matricula: event.target.value,
                  }))
                }
              >
                {selectableEmployees.map((employee) => (
                  <option key={employee.matricula} value={employee.matricula}>
                    {employee.name}
                  </option>
                ))}
              </select>
            </label>

            <label>
              <span>Inicio</span>
              <input
                type="date"
                value={form.startDate}
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    startDate: event.target.value,
                  }))
                }
              />
            </label>

            <label>
              <span>Dias solicitados</span>
              <input
                type="number"
                min="1"
                max="30"
                value={form.daysRequested}
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    daysRequested: Number(event.target.value),
                  }))
                }
              />
            </label>

            <label className="full-span">
              <span>Periodo aquisitivo</span>
              <select
                value={form.acquisitionPeriod}
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    acquisitionPeriod: event.target.value,
                  }))
                }
                disabled={periodOptions.length === 0}
              >
                {periodOptions.length === 0 ? (
                  <option value="">Nenhum periodo liberado</option>
                ) : (
                  periodOptions.map((period) => (
                    <option key={period} value={period}>
                      {period}
                    </option>
                  ))
                )}
              </select>
            </label>

            {selectedEmployee ? (
              <div className="full-span info-banner">
                <strong>{selectedEmployee.name}</strong>
                <p>
                  Status: {selectedEmployee.status}
                  {selectedEmployee.statusNote ? ` - ${selectedEmployee.statusNote}` : ""}
                </p>
                {blockedReason ? <p>Bloqueio: {blockedReason}</p> : null}
              </div>
            ) : null}

            <button
              type="submit"
              className="btn btn-primary"
              disabled={Boolean(blockedReason) || periodOptions.length === 0}
            >
              Enviar para aprovacao
            </button>
          </form>
        </article>

        <article className="panel">
          <div className="panel-header">
            <div>
              <p className="eyebrow">Historico recente</p>
              <h3>Solicitacoes registradas</h3>
            </div>
          </div>

          <div className="request-stack">
            {sortedRequests.map((request) => (
              <div key={request.id} className="request-card">
                <div className="request-card-layout">
                  <div className="request-card-content">
                    <strong>{request.employeeName}</strong>
                    <p className="muted">
                      {request.management} - {request.daysRequested} dias
                    </p>
                    <p className="muted">
                      Inicio: {formatDateDisplay(request.startDate)} | Periodo aquisitivo:{" "}
                      {request.acquisitionPeriod}
                    </p>
                    {request.status === "solicitado" ? (
                      <p className="warning-text">
                        Aprovado pela gestao. Falta anexar o formulario assinado para concluir.
                      </p>
                    ) : null}
                    {request.status === "em_validacao" ? (
                      <p className="warning-text">
                        Formulario assinado anexado. Aguardando validacao final do documento.
                      </p>
                    ) : null}
                    {request.observation ? (
                      <p className="warning-text">Observacao: {request.observation}</p>
                    ) : null}
                    {request.hasSignedForm ? (
                      <p className="muted">
                        Formulario assinado anexado em{" "}
                        {formatDateDisplay(request.signedFormUploadedAt?.slice(0, 10) ?? "")}
                      </p>
                    ) : null}
                    {!request.acquisitionPeriodValid ? (
                      <p className="warning-text">{request.validationMessage}</p>
                    ) : null}
                  </div>

                  <div className="request-card-actions-side">
                    <div className="request-card-actions-top">
                      <span className={`pill pill-${request.status}`}>
                        {request.status}
                      </span>
                      <button
                        type="button"
                        className="btn btn-secondary btn-icon-only"
                        title="Editar"
                        aria-label="Editar"
                        onClick={() => void onEditRequest(request)}
                      >
                        <ActionIcon name="edit" />
                      </button>
                    </div>

                    {request.status === "solicitado" ||
                    request.status === "em_validacao" ||
                    request.status === "aprovado" ||
                    request.status === "finalizado" ? (
                      <div className="request-card-actions-bottom">
                        <button
                          type="button"
                          className="btn btn-primary btn-icon-only"
                          title="Imprimir termo"
                          aria-label="Imprimir termo"
                          onClick={() => onPrintRequest(request.id)}
                        >
                          <ActionIcon name="print" />
                        </button>
                        {request.status === "solicitado" ? (
                          <label
                            className="btn btn-secondary btn-file btn-icon-only"
                            title="Anexar assinado"
                            aria-label="Anexar assinado"
                          >
                            <ActionIcon name="attach" />
                            <input
                              type="file"
                              accept=".pdf,.png,.jpg,.jpeg"
                              onChange={(event) => void handleSignedFormSelection(request, event)}
                            />
                          </label>
                        ) : null}
                        {request.hasSignedForm ? (
                          <button
                            type="button"
                            className="btn btn-secondary btn-icon-only"
                            title="Abrir anexo"
                            aria-label="Abrir anexo"
                            onClick={() => onOpenSignedForm(request.id)}
                          >
                            <ActionIcon name="attach" />
                          </button>
                        ) : null}
                      </div>
                    ) : null}
                  </div>
                </div>
              </div>
            ))}
            {sortedRequests.length === 0 ? (
              <p className="empty-state">Nenhuma solicitacao enviada por voce ainda.</p>
            ) : null}
          </div>
        </article>
      </section>
    </main>
  )
}

export default Solicitacoes
