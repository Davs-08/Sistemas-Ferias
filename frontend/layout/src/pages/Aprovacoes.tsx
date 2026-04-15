import { useMemo, useState } from "react"
import ActionIcon from "../components/ActionIcon"
import type { RequestStatus, VacationRequest } from "../data/vacationData"
import { formatDateDisplay } from "../utils/date"

type AprovacoesProps = {
  requests: VacationRequest[]
  managements: string[]
  onUpdateStatus: (id: number, status: RequestStatus, observation?: string) => void
  onEditRequest: (request: VacationRequest) => Promise<void>
  onPrintRequest: (requestId: number) => void
  onUploadSignedForm: (requestId: number, file: File) => Promise<void>
  onOpenSignedForm: (requestId: number) => void
}

const Aprovacoes = ({
  requests,
  managements,
  onUpdateStatus,
  onEditRequest,
  onPrintRequest,
  onUploadSignedForm,
  onOpenSignedForm,
}: AprovacoesProps) => {
  const [observations, setObservations] = useState<Record<number, string>>({})
  const [selectedManagement, setSelectedManagement] = useState<string>("Todas")
  const [selectedStatus, setSelectedStatus] = useState<"todos" | RequestStatus>("todos")
  const [selectedMonth, setSelectedMonth] = useState<string>("todos")
  const [previewRequest, setPreviewRequest] = useState<VacationRequest | null>(null)

  const visibleRequests = useMemo(() => {
    const today = new Date()
    today.setHours(0, 0, 0, 0)

    const priorityByStatus: Record<RequestStatus, number> = {
      pendente: 0,
      solicitado: 1,
      em_validacao: 2,
      aprovado: 3,
      reprovado: 4,
      finalizado: 5,
    }

    return requests
      .filter((request) => {
        if (request.status !== "aprovado" || !request.endDate) {
          return true
        }

        const endDate = new Date(`${request.endDate}T00:00:00`)
        return Number.isNaN(endDate.getTime()) || endDate >= today
      })
      .filter((request) =>
        selectedManagement === "Todas" ? true : request.management === selectedManagement,
      )
      .filter((request) =>
        selectedStatus === "todos" ? true : request.status === selectedStatus,
      )
      .filter((request) => {
        if (selectedMonth === "todos" || !request.startDate) {
          return true
        }

        return request.startDate.slice(5, 7) === selectedMonth
      })
      .sort((first, second) => {
        const statusDifference =
          priorityByStatus[first.status] - priorityByStatus[second.status]

        if (statusDifference !== 0) {
          return statusDifference
        }

        return (first.startDate ?? "").localeCompare(second.startDate ?? "")
      })
  }, [requests, selectedManagement, selectedMonth, selectedStatus])

  const handleRejectRequest = async (request: VacationRequest) => {
    const confirmed = window.confirm(
      `Deseja mesmo reprovar a solicitacao de ${request.employeeName}?`,
    )

    if (!confirmed) {
      return
    }

    const currentObservation = observations[request.id] ?? ""
    const observation = window.prompt(
      "Informe a observacao da reprovacao:",
      currentObservation,
    )

    if (observation === null) {
      return
    }

    setObservations((current) => ({
      ...current,
      [request.id]: observation,
    }))

    await onUpdateStatus(request.id, "reprovado", observation)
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

  const previewUrl = previewRequest
    ? `/api/solicitacoes/${previewRequest.id}/formulario-assinado`
    : ""

  const previewFileName = previewRequest?.signedFormFileName?.toLowerCase() ?? ""
  const isImagePreview =
    previewFileName.endsWith(".png") ||
    previewFileName.endsWith(".jpg") ||
    previewFileName.endsWith(".jpeg")

  return (
    <main className="page-shell">
      <section className="hero-panel compact">
        <div>
          <p className="eyebrow">Decisao gerencial</p>
          <h2 className="section-title">Central de aprovacoes</h2>
          <p className="section-copy">
            Analisar aquisicoes, aprovar, reprovar, anexar e validar documentos.
          </p>
        </div>

        <div className="approvals-filters">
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
                setSelectedStatus(event.target.value as "todos" | RequestStatus)
              }
            >
              <option value="todos">Todos</option>
              <option value="pendente">Pendente</option>
              <option value="solicitado">Solicitado</option>
              <option value="em_validacao">Em validacao</option>
              <option value="aprovado">Aprovado</option>
              <option value="reprovado">Reprovado</option>
              <option value="finalizado">Finalizado</option>
            </select>
          </label>

          <label className="filter-box">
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
      </section>

      <section className="panel">
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Funcionario</th>
                <th>Periodo</th>
                <th>Gerencia</th>
                <th>Status</th>
                <th>Observacao</th>
                <th>Acoes</th>
              </tr>
            </thead>

            <tbody>
              {visibleRequests.map((request) => (
                <tr key={request.id}>
                  <td>{request.employeeName}</td>
                  <td>
                    {formatDateDisplay(request.startDate)} a {formatDateDisplay(request.endDate)}
                  </td>
                  <td>{request.management}</td>
                  <td>
                    <span className={`pill pill-${request.status}`}>
                      {request.status}
                    </span>
                  </td>
                  <td>
                    <input
                      className="inline-input"
                      type="text"
                      value={observations[request.id] ?? ""}
                      onChange={(event) =>
                        setObservations((current) => ({
                          ...current,
                          [request.id]: event.target.value,
                        }))
                      }
                      placeholder="Observacao da decisao"
                    />
                  </td>
                  <td>
                    {request.status === "finalizado" ? (
                      <span className="muted">Sem acoes</span>
                    ) : request.status === "solicitado" ? (
                      <div className="action-row action-row-grid-two">
                        <button
                          type="button"
                          className="btn btn-primary btn-icon-only"
                          title="Imprimir termo"
                          aria-label="Imprimir termo"
                          onClick={() => onPrintRequest(request.id)}
                        >
                          <ActionIcon name="print" />
                        </button>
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
                        <button
                          type="button"
                          className="btn btn-secondary btn-icon-only"
                          title="Editar"
                          aria-label="Editar"
                          onClick={() => void onEditRequest(request)}
                        >
                          <ActionIcon name="edit" />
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
                    ) : request.status === "em_validacao" ? (
                      <div className="action-row action-row-grid-two">
                        <button
                          type="button"
                          className="btn btn-primary btn-icon-only"
                          title="Imprimir termo"
                          aria-label="Imprimir termo"
                          onClick={() => onPrintRequest(request.id)}
                        >
                          <ActionIcon name="print" />
                        </button>
                        <button
                          type="button"
                          className="btn btn-secondary btn-icon-only"
                          title="Visualizar anexo"
                          aria-label="Visualizar anexo"
                          onClick={() => setPreviewRequest(request)}
                        >
                          <ActionIcon name="attach" />
                        </button>
                        <button
                          type="button"
                          className="btn btn-approve btn-icon-only"
                          title="Validar documento"
                          aria-label="Validar documento"
                          onClick={() =>
                            onUpdateStatus(
                              request.id,
                              "aprovado",
                              observations[request.id] ?? "",
                            )
                          }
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
                    ) : request.status === "aprovado" ? (
                      <div className="action-row action-row-grid-two">
                        <button
                          type="button"
                          className="btn btn-primary btn-icon-only"
                          title="Imprimir termo"
                          aria-label="Imprimir termo"
                          onClick={() => onPrintRequest(request.id)}
                        >
                          <ActionIcon name="print" />
                        </button>
                        {request.hasSignedForm ? (
                          <button
                            type="button"
                            className="btn btn-secondary btn-icon-only"
                            title="Visualizar anexo"
                            aria-label="Visualizar anexo"
                            onClick={() => setPreviewRequest(request)}
                          >
                            <ActionIcon name="attach" />
                          </button>
                        ) : (
                          <span className="muted approval-action-placeholder">Sem anexo</span>
                        )}
                        <button
                          type="button"
                          className="btn btn-secondary btn-icon-only"
                          title="Editar"
                          aria-label="Editar"
                          onClick={() => void onEditRequest(request)}
                        >
                          <ActionIcon name="edit" />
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
                    ) : (
                      <div className="action-row action-row-grid-two">
                        <button
                          type="button"
                          className="btn btn-approve btn-icon-only"
                          title="Aprovar"
                          aria-label="Aprovar"
                          onClick={() =>
                            onUpdateStatus(
                              request.id,
                              "aprovado",
                              observations[request.id] ?? "",
                            )
                          }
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
                    )}
                  </td>
                </tr>
              ))}
              {visibleRequests.length === 0 ? (
                <tr>
                  <td colSpan={6}>
                    <p className="empty-state">
                      Nenhuma solicitacao pendente ou ativa para exibicao.
                    </p>
                  </td>
                </tr>
              ) : null}
            </tbody>
          </table>
        </div>
      </section>

      {previewRequest ? (
        <div className="notification-overlay" role="presentation">
          <section className="document-modal" role="dialog" aria-modal="true">
            <div className="panel-header">
              <div>
                <p className="eyebrow">Documento Assinado</p>
                <h3>{previewRequest.employeeName}</h3>
              </div>
              <div className="action-row action-row-inline">
                <button
                  type="button"
                  className="btn btn-secondary btn-icon-only"
                  title="Abrir em nova aba"
                  aria-label="Abrir em nova aba"
                  onClick={() => onOpenSignedForm(previewRequest.id)}
                >
                  <ActionIcon name="attach" />
                </button>
                <button
                  type="button"
                  className="btn btn-primary"
                  onClick={() => setPreviewRequest(null)}
                >
                  Fechar
                </button>
              </div>
            </div>

            <div className="document-preview-shell">
              {isImagePreview ? (
                <img
                  className="document-preview-image"
                  src={previewUrl}
                  alt={`Documento assinado de ${previewRequest.employeeName}`}
                />
              ) : (
                <iframe
                  className="document-preview-frame"
                  src={previewUrl}
                  title={`Documento assinado de ${previewRequest.employeeName}`}
                />
              )}
            </div>
          </section>
        </div>
      ) : null}
    </main>
  )
}

export default Aprovacoes
