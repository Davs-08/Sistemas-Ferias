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
    requestFormFile?: File | null
  }) => Promise<number | null>
  currentUserMatricula: string
}

const FRACTION_OPTIONS = [10, 15, 20, 30]

const Solicitacoes = ({
  employees,
  requests,
  managements,
  onSubmitRequest,
  currentUserMatricula,
}: SolicitacoesProps) => {
  const [selectedManagement, setSelectedManagement] = useState<string>("Todas")

  const selectableEmployees = useMemo(() => {
    if (selectedManagement === "Todas") {
      return employees
    }

    return employees.filter((employee) => employee.management === selectedManagement)
  }, [employees, selectedManagement])

  const [form, setForm] = useState({
    matricula: selectableEmployees[0]?.matricula ?? "",
    startDate: "",
    daysRequested: 10,
    acquisitionPeriod: selectableEmployees[0]?.availableAcquisitionPeriods[0] ?? "",
  })
  const [requestFormFile, setRequestFormFile] = useState<File | null>(null)
  const [dynamicPeriodOptions, setDynamicPeriodOptions] = useState<string[]>([])
  const [periodBalances, setPeriodBalances] = useState<Record<string, number>>({})
  const [periodLoadError, setPeriodLoadError] = useState("")
  const [requiresSignedRequest, setRequiresSignedRequest] = useState(false)
  const [openPeriodsCount, setOpenPeriodsCount] = useState(0)

  const selectedEmployee = useMemo(
    () => selectableEmployees.find((employee) => employee.matricula === form.matricula) ?? null,
    [form.matricula, selectableEmployees],
  )

  const employeeBlockedReason = selectedEmployee?.hasPendingRequest
    ? selectedEmployee.requestBlockedReason ?? ""
    : !selectedEmployee?.admissionDate
      ? selectedEmployee?.requestBlockedReason ?? ""
      : ""
  const blockedReason = periodLoadError || employeeBlockedReason
  const periodOptions = form.startDate
    ? dynamicPeriodOptions
    : selectedEmployee?.availableAcquisitionPeriods ?? []
  const selectedPeriodBalance =
    periodBalances[form.acquisitionPeriod] ?? selectedEmployee?.balance ?? 0
  const dayOptions = FRACTION_OPTIONS.filter((days) => days <= selectedPeriodBalance)
  const needsSignedRequest = requiresSignedRequest || !selectedEmployee?.plannedVacation
  const displayedOpenPeriodsCount = form.startDate
    ? openPeriodsCount
    : selectedEmployee?.openAcquisitionPeriodsCount ?? selectedEmployee?.availableAcquisitionPeriods.length ?? 0

  const sortedRequests = useMemo(() => {
    const priorityByStatus = {
      pendente: 0,
      solicitado: 1,
      em_validacao: 2,
      aprovado: 3,
      reprovado: 4,
      finalizado: 5,
      nao_gozado: 6,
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
      setRequestFormFile(null)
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
      setPeriodBalances({})
      setPeriodLoadError("")
      setRequiresSignedRequest(!selectedEmployee?.plannedVacation)
      setOpenPeriodsCount(selectedEmployee?.openAcquisitionPeriodsCount ?? 0)
      return
    }

    let cancelled = false

    const loadPeriods = async () => {
      try {
        const response = await api.get<{
          availablePeriods: string[]
          periodBalances: Record<string, number>
          openPeriodsCount: number
          requiresSignedRequest: boolean
          blockedReason: string
        }>(`/funcionarios/${selectedEmployee.matricula}/periodos-disponiveis`, {
          params: {
            data_inicio: form.startDate,
            viewer_matricula: currentUserMatricula,
          },
        })

        if (cancelled) {
          return
        }

        setDynamicPeriodOptions(response.data.availablePeriods)
        setPeriodBalances(response.data.periodBalances ?? {})
        setOpenPeriodsCount(response.data.openPeriodsCount ?? 0)
        setRequiresSignedRequest(response.data.requiresSignedRequest)
        setPeriodLoadError(response.data.blockedReason)
        setForm((current) => ({
          ...current,
          acquisitionPeriod: response.data.availablePeriods[0] ?? "",
        }))
      } catch (error: any) {
        if (cancelled) {
          return
        }

        setDynamicPeriodOptions([])
        setPeriodBalances({})
        setRequiresSignedRequest(!selectedEmployee?.plannedVacation)
        setOpenPeriodsCount(0)
        setPeriodLoadError(
          error?.response?.data?.detail ?? "Nao foi possivel carregar os periodos aquisitivos.",
        )
      }
    }

    void loadPeriods()

    return () => {
      cancelled = true
    }
  }, [currentUserMatricula, form.startDate, selectedEmployee])

  useEffect(() => {
    if (!dayOptions.length) {
      return
    }

    if (!dayOptions.includes(form.daysRequested)) {
      setForm((current) => ({
        ...current,
        daysRequested: dayOptions[0],
      }))
    }
  }, [dayOptions, form.daysRequested])

  const handleSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault()

    if (
      !form.matricula ||
      !form.startDate ||
      !form.acquisitionPeriod ||
      blockedReason ||
      !dayOptions.includes(form.daysRequested) ||
      (needsSignedRequest && !requestFormFile)
    ) {
      return
    }

    const noticeWindow = window.open("about:blank", "_blank")
    const requestId = await onSubmitRequest({
      ...form,
      requestFormFile,
    })
    if (requestId && noticeWindow) {
      noticeWindow.location.href = `/api/solicitacoes/${requestId}/comprovante`
    } else {
      noticeWindow?.close()
    }
    setForm((current) => ({
      ...current,
      startDate: "",
      daysRequested: dayOptions[0] ?? 10,
    }))
    setRequestFormFile(null)
  }

  return (
    <main className="page-shell">
      <section className="content-grid">
        <article className="panel">
          <div className="panel-header">
            <div>
              <p className="eyebrow">Nova Aquisicao</p>
              <h3>Registrar ferias para assinatura do aviso</h3>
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
                onChange={(event) => {
                  setForm((current) => ({
                    ...current,
                    matricula: event.target.value,
                  }))
                  setRequestFormFile(null)
                }}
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
              <span>Dias</span>
              <select
                value={dayOptions.includes(form.daysRequested) ? String(form.daysRequested) : ""}
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    daysRequested: Number(event.target.value),
                  }))
                }
                disabled={dayOptions.length === 0}
              >
                {dayOptions.length === 0 ? (
                  <option value="">Sem saldo disponivel</option>
                ) : (
                  dayOptions.map((days) => (
                    <option key={days} value={days}>
                      {days} dias
                    </option>
                  ))
                )}
              </select>
            </label>

            {needsSignedRequest ? (
              <div className="full-span request-edit-upload">
                <span>Requerimento de ferias assinado</span>
                <div className="request-edit-upload-row">
                  <label className="btn btn-secondary btn-file">
                    <ActionIcon name="attach" />
                    Anexar requerimento
                    <input
                      type="file"
                      accept=".pdf,.png,.jpg,.jpeg"
                      onChange={(event) => setRequestFormFile(event.target.files?.[0] ?? null)}
                    />
                  </label>
                  {requestFormFile ? (
                    <p className="muted request-edit-file-name">{requestFormFile.name}</p>
                  ) : (
                    <p className="warning-text request-edit-file-name">
                      Obrigatorio para ferias nao planejadas.
                    </p>
                  )}
                </div>
              </div>
            ) : null}

            {selectedEmployee ? (
              <div className="full-span info-banner">
                <strong>{selectedEmployee.name}</strong>
                <p>
                  Status: {selectedEmployee.status}
                  {selectedEmployee.statusNote ? ` - ${selectedEmployee.statusNote}` : ""}
                </p>
                <p>
                  Periodos aquisitivos em aberto:{" "}
                  <strong>{displayedOpenPeriodsCount}</strong>
                </p>
                <p>
                  Periodo mais antigo para abatimento:{" "}
                  <strong>{form.acquisitionPeriod || "--"}</strong>
                </p>
                <p>
                  Saldo disponivel nesse periodo:{" "}
                  <strong>{selectedPeriodBalance > 0 ? selectedPeriodBalance : 0} dia(s)</strong>
                </p>
                {blockedReason ? <p>Bloqueio: {blockedReason}</p> : null}
              </div>
            ) : null}

            <button
              type="submit"
              className="btn btn-primary"
              disabled={
                Boolean(blockedReason) ||
                periodOptions.length === 0 ||
                dayOptions.length === 0 ||
                (needsSignedRequest && !requestFormFile)
              }
            >
              Registrar ferias
            </button>
          </form>
        </article>

        <article className="panel">
          <div className="panel-header">
            <div>
              <p className="eyebrow">Historico recente</p>
              <h3>Aquisicoes registradas</h3>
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
                    <p className="muted">
                      Periodo de gozo: {formatDateDisplay(request.startDate)} ate{" "}
                      {formatDateDisplay(request.endDate)}
                    </p>
                    {!request.acquisitionPeriodValid ? (
                      <p className="warning-text">{request.validationMessage}</p>
                    ) : null}
                  </div>

                  <div className="request-card-actions-side">
                    <div className="request-card-actions-top">
                      <span className={`pill pill-${request.status}`}>{request.status}</span>
                    </div>
                  </div>
                </div>
              </div>
            ))}
            {sortedRequests.length === 0 ? (
              <p className="empty-state">Nenhuma aquisicao enviada por voce ainda.</p>
            ) : null}
          </div>
        </article>
      </section>
    </main>
  )
}

export default Solicitacoes
