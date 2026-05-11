import { Fragment, useMemo, useState } from "react"
import ActionIcon from "../components/ActionIcon"
import EditVacationInlineForm from "../components/EditVacationInlineForm"
import type { VacationRequest } from "../data/vacationData"
import { formatDateDisplay } from "../utils/date"

type ApprovalFilter =
  | "todos"
  | "solicitado"
  | "aprovado"
  | "finalizado"
  | "nao_gozado"
  | "pendente_requerimento"
  | "pendente_assinatura"
  | "em_validacao"
  | "reprovado"

type AprovacoesProps = {
  requests: VacationRequest[]
  managements: string[]
  onSubmitEditRequest: (payload: {
    requestId: number
    startDate: string
    daysRequested: number
    file: File
  }) => Promise<void>
  onDeleteRequest: (request: VacationRequest) => Promise<void>
  onPrintRequest: (requestId: number) => void
  onUploadSignedForm: (requestId: number, file: File) => Promise<void>
  onOpenSignedForm: (requestId: number) => void
  onOpenRequestForm: (requestId: number) => void
  onUploadEditDocument: (requestId: number, file: File) => Promise<void>
  onOpenEditDocument: (requestId: number) => void
  onReviewEdit: (id: number, status: "aprovado" | "reprovado", observation?: string) => Promise<void>
  onAttestVacation: (request: VacationRequest, enteredVacation: boolean) => Promise<void>
  currentUserRoleKey: string
  onExportVacationReport: (management?: string) => void
}

const Aprovacoes = ({
  requests,
  managements,
  onSubmitEditRequest,
  onDeleteRequest,
  onPrintRequest,
  onUploadSignedForm,
  onOpenSignedForm,
  onOpenRequestForm,
  onUploadEditDocument,
  onOpenEditDocument,
  onReviewEdit,
  onAttestVacation,
  currentUserRoleKey,
  onExportVacationReport,
}: AprovacoesProps) => {
  const [observations, setObservations] = useState<Record<number, string>>({})
  const [selectedManagement, setSelectedManagement] = useState<string>("Todas")
  const [selectedStatus, setSelectedStatus] = useState<ApprovalFilter>("todos")
  const [selectedMonth, setSelectedMonth] = useState<string>("todos")
  const [previewRequest, setPreviewRequest] = useState<VacationRequest | null>(null)
  const [editingRequestId, setEditingRequestId] = useState<number | null>(null)
  const [expandedNotesRequestId, setExpandedNotesRequestId] = useState<number | null>(null)

  const visibleRequests = useMemo(() => {
    return requests
      .filter((request) => ["solicitado", "aprovado", "finalizado", "nao_gozado"].includes(request.status))
      .filter((request) =>
        selectedManagement === "Todas" ? true : request.management === selectedManagement,
      )
      .filter((request) => {
        if (selectedStatus === "todos") {
          return true
        }

        if (
          selectedStatus === "aprovado" ||
          selectedStatus === "solicitado" ||
          selectedStatus === "finalizado" ||
          selectedStatus === "nao_gozado"
        ) {
          return request.status === selectedStatus
        }

        return request.editStatus === selectedStatus
      })
      .filter((request) => {
        if (selectedMonth === "todos" || !request.startDate) {
          return true
        }

        return request.startDate.slice(5, 7) === selectedMonth
      })
      .sort((first, second) => {
        const startDiff = (second.startDate ?? "").localeCompare(first.startDate ?? "")
        if (startDiff !== 0) {
          return startDiff
        }

        const requestDateDiff = (second.requestDate ?? "").localeCompare(first.requestDate ?? "")
        if (requestDateDiff !== 0) {
          return requestDateDiff
        }

        return second.id - first.id
      })
  }, [requests, selectedManagement, selectedMonth, selectedStatus])

  const canValidateEdit = currentUserRoleKey === "secretaria_executiva"

  const handleEditDocumentSelection = async (
    request: VacationRequest,
    event: React.ChangeEvent<HTMLInputElement>,
  ) => {
    const file = event.target.files?.[0]
    event.target.value = ""

    if (!file) {
      return
    }

    await onUploadEditDocument(request.id, file)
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

  const handleRejectEdit = async (request: VacationRequest) => {
    const observation = window.prompt(
      "Informe a observacao da reprovacao da alteracao:",
      observations[request.id] ?? "",
    )

    if (observation === null) {
      return
    }

    setObservations((current) => ({
      ...current,
      [request.id]: observation,
    }))

    await onReviewEdit(request.id, "reprovado", observation)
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

  const toggleInlineEdit = (requestId: number) => {
    setEditingRequestId((current) => (current === requestId ? null : requestId))
  }

  const toggleRequestNotes = (requestId: number) => {
    setExpandedNotesRequestId((current) => (current === requestId ? null : requestId))
  }

  const formatDateTimeDisplay = (value?: string | null) => {
    if (!value) {
      return "--"
    }

    const [datePart, timePart] = value.split(" ")
    const formattedDate = formatDateDisplay(datePart)
    return timePart ? `${formattedDate} ${timePart}` : formattedDate
  }

  const canPrintVacationNotice = (request: VacationRequest) => {
    if (!["solicitado", "aprovado", "finalizado"].includes(request.status) || !request.startDate) {
      return false
    }
    return true
  }

  const canAttestVacation = (request: VacationRequest) => {
    if (request.status !== "aprovado" || !request.startDate) {
      return false
    }

    const startDate = new Date(`${request.startDate}T00:00:00`)
    if (Number.isNaN(startDate.getTime())) {
      return false
    }

    const today = new Date()
    today.setHours(0, 0, 0, 0)
    return startDate <= today
  }

  const getVacationNoticeSummary = (request: VacationRequest) => {
    if (!request.startDate) {
      return "Data de inicio do gozo nao informada."
    }

    const today = new Date()
    today.setHours(0, 0, 0, 0)

    const startDate = new Date(`${request.startDate}T00:00:00`)
    if (Number.isNaN(startDate.getTime())) {
      return "Data de inicio do gozo invalida."
    }

    const msPerDay = 1000 * 60 * 60 * 24
    const daysUntilStart = Math.ceil((startDate.getTime() - today.getTime()) / msPerDay)

    if (daysUntilStart >= 1) {
      return request.status === "solicitado"
        ? "Aviso disponivel para assinatura. Anexe o aviso assinado para aprovar."
        : "Aviso de ferias disponivel para impressao."
    }

    return request.status === "solicitado"
      ? "Aviso disponivel para regularizar assinatura."
      : "Ferias ja iniciadas; mantenha o aviso assinado anexado."
  }

  const getEditRequestSummary = (request: VacationRequest) => {
    if (request.hasEditDocument) {
      return `Requerimento assinado anexado em ${formatDateTimeDisplay(request.editDocumentUploadedAt)}.`
    }

    if (request.hasEditRequest) {
      return `Requerimento inicial anexado em ${formatDateTimeDisplay(request.editRequestUploadedAt)} e aguardando assinatura.`
    }

    if (request.editRequestedStartDate || request.editStatus) {
      return "Alteracao registrada sem requerimento inicial anexado."
    }

    return "Sem requerimento de alteracao anexado."
  }

  const getVacationRequestSummary = (request: VacationRequest) => {
    if (request.hasRequestForm) {
      return `Requerimento assinado anexado em ${formatDateTimeDisplay(request.requestFormUploadedAt)}.`
    }

    return "Sem requerimento assinado anexado."
  }

  const previewUrl = previewRequest
    ? `/api/solicitacoes/${previewRequest.id}/documento-edicao`
    : ""
  const previewFileName = (
    previewRequest?.editDocumentFileName || previewRequest?.editRequestFileName || ""
  ).toLowerCase()
  const isImagePreview =
    previewFileName.endsWith(".png") ||
    previewFileName.endsWith(".jpg") ||
    previewFileName.endsWith(".jpeg")

  return (
    <main className="page-shell">
      <section className="hero-panel compact">
        <div>
          <p className="eyebrow">Edicoes e ferias aprovadas</p>
          <h2 className="section-title">Central de aprovacoes</h2>
          <p className="section-copy">
            Consulte as ferias aprovadas, acompanhe alteracoes de data e valide documentos da
            secretaria executiva.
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
            <span>Filtro</span>
            <select
              value={selectedStatus}
              onChange={(event) => setSelectedStatus(event.target.value as ApprovalFilter)}
            >
              <option value="todos">Todos</option>
              <option value="solicitado">Aguardando aviso assinado</option>
              <option value="aprovado">Aprovados</option>
              <option value="finalizado">Finalizados</option>
              <option value="nao_gozado">Nao gozados</option>
              <option value="pendente_requerimento">Aguardando requerimento</option>
              <option value="pendente_assinatura">Aguardando assinatura</option>
              <option value="em_validacao">Edicao em validacao</option>
              <option value="reprovado">Edicao reprovada</option>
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

          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => onExportVacationReport(selectedManagement)}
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
                <th>Funcionario</th>
                <th>Periodo oficial</th>
                <th>Gerencia</th>
                <th>Status</th>
                <th>Edicao</th>
                <th>Observacoes</th>
                <th>Acoes</th>
              </tr>
            </thead>

            <tbody>
              {visibleRequests.map((request) => (
                <Fragment key={request.id}>
                  <tr>
                    <td>{request.employeeName}</td>
                    <td>
                      {formatDateDisplay(request.startDate)} a {formatDateDisplay(request.endDate)}
                    </td>
                    <td>{request.management}</td>
                    <td>
                      <span className={`pill pill-${request.status}`}>{request.status}</span>
                    </td>
                    <td>
                      {request.editStatus ? (
                        <div>
                          <span className={`pill pill-${request.editStatus}`}>{request.editStatus}</span>
                          {request.editRequestedStartDate ? (
                            <p className="muted">
                              Nova previsao: {formatDateDisplay(request.editRequestedStartDate)}
                              {request.editRequestedEndDate
                                ? ` ate ${formatDateDisplay(request.editRequestedEndDate)}`
                                : ""}
                              {request.editRequestedDays ? ` (${request.editRequestedDays} dias)` : ""}
                            </p>
                          ) : null}
                          {request.hasEditRequest && !request.hasEditDocument ? (
                            <p className="muted">Requerimento inicial anexado, aguardando assinatura.</p>
                          ) : null}
                        </div>
                      ) : (
                        <span className="muted">Sem alteracao</span>
                      )}
                    </td>
                    <td>
                      <button
                        type="button"
                        className="btn btn-secondary approval-notes-toggle"
                        onClick={() => toggleRequestNotes(request.id)}
                      >
                        {expandedNotesRequestId === request.id ? "Ocultar" : "Observacoes"}
                      </button>
                    </td>
                    <td>
                      <div className="action-row action-row-grid-two">
                        <button
                          type="button"
                          className="btn btn-secondary btn-icon-only"
                          title="Editar data"
                          aria-label="Editar data"
                          onClick={() => toggleInlineEdit(request.id)}
                          disabled={request.status !== "aprovado" || request.editStatus === "em_validacao"}
                        >
                          <ActionIcon name="edit" />
                        </button>

                        {canPrintVacationNotice(request) ? (
                          <button
                            type="button"
                            className="btn btn-primary btn-icon-only"
                            title="Imprimir aviso"
                            aria-label="Imprimir aviso"
                            onClick={() => onPrintRequest(request.id)}
                          >
                            <ActionIcon name="print" />
                          </button>
                        ) : null}

                        {canAttestVacation(request) ? (
                          <>
                            <button
                              type="button"
                              className="btn btn-approve btn-icon-only"
                              title="Atestar gozo"
                              aria-label="Atestar gozo"
                              onClick={() => void onAttestVacation(request, true)}
                            >
                              <ActionIcon name="approve" />
                            </button>
                            <button
                              type="button"
                              className="btn btn-reject btn-icon-only"
                              title="Nao gozou"
                              aria-label="Nao gozou"
                              onClick={() => void onAttestVacation(request, false)}
                            >
                              <ActionIcon name="reject" />
                            </button>
                          </>
                        ) : null}

                        <label
                          className="btn btn-secondary btn-icon-only btn-file"
                          title={request.hasSignedForm ? "Trocar aviso assinado" : "Anexar aviso assinado"}
                          aria-label={request.hasSignedForm ? "Trocar aviso assinado" : "Anexar aviso assinado"}
                        >
                          <ActionIcon name="attach" />
                          <input
                            type="file"
                            accept=".pdf,.png,.jpg,.jpeg"
                            aria-label={`Anexar aviso assinado de ${request.employeeName}`}
                            onChange={(event) => void handleSignedFormSelection(request, event)}
                          />
                        </label>

                        {canValidateEdit && request.editStatus === "em_validacao" ? (
                          <>
                            <button
                              type="button"
                              className="btn btn-approve btn-icon-only"
                              title="Aprovar alteracao"
                              aria-label="Aprovar alteracao"
                              onClick={() =>
                                onReviewEdit(
                                  request.id,
                                  "aprovado",
                                  observations[request.id] ?? request.editObservation ?? "",
                                )
                              }
                            >
                              <ActionIcon name="approve" />
                            </button>
                            <button
                              type="button"
                              className="btn btn-reject btn-icon-only"
                              title="Reprovar alteracao"
                              aria-label="Reprovar alteracao"
                              onClick={() => void handleRejectEdit(request)}
                            >
                              <ActionIcon name="reject" />
                            </button>
                          </>
                        ) : null}

                        {request.hasEditRequest ? (
                          <label
                            className="btn btn-secondary btn-icon-only btn-file"
                            title="Anexar req. assinado"
                            aria-label="Anexar req. assinado"
                          >
                            <ActionIcon name="attach" />
                            <input
                              type="file"
                              accept=".pdf,.png,.jpg,.jpeg"
                              aria-label={`Anexar requerimento assinado de ${request.employeeName}`}
                              onChange={(event) => void handleEditDocumentSelection(request, event)}
                            />
                          </label>
                        ) : null}

                        <button
                          type="button"
                          className="btn btn-reject btn-icon-only"
                          title="Excluir"
                          aria-label="Excluir"
                          onClick={() => void onDeleteRequest(request)}
                          disabled={request.status === "finalizado"}
                        >
                          <ActionIcon name="reject" />
                        </button>
                      </div>
                    </td>
                  </tr>

                  {expandedNotesRequestId === request.id ? (
                    <tr>
                      <td colSpan={7}>
                        <div className="approval-notes-panel">
                          <div className="approval-notes-grid">
                            <section className="approval-note-card">
                              <strong>Aviso de ferias</strong>
                              <p>{getVacationNoticeSummary(request)}</p>
                              <p>
                                {request.hasSignedForm
                                  ? `Aviso assinado anexado em ${formatDateTimeDisplay(request.signedFormUploadedAt)}.`
                                  : "Aviso assinado ainda nao anexado."}
                              </p>
                              {request.hasSignedForm ? (
                                <div className="approval-note-actions">
                                  <button
                                    type="button"
                                    className="btn btn-secondary"
                                    onClick={() => onOpenSignedForm(request.id)}
                                  >
                                    <ActionIcon name="view" />
                                    Visualizar aviso assinado
                                  </button>
                                </div>
                              ) : null}
                            </section>

                            <section className="approval-note-card">
                              <strong>Requerimento de ferias</strong>
                              <p>{getVacationRequestSummary(request)}</p>
                              {request.hasRequestForm ? (
                                <div className="approval-note-actions">
                                  <button
                                    type="button"
                                    className="btn btn-secondary"
                                    onClick={() => onOpenRequestForm(request.id)}
                                  >
                                    <ActionIcon name="view" />
                                    Visualizar requerimento
                                  </button>
                                </div>
                              ) : null}
                            </section>

                            <section className="approval-note-card">
                              <strong>Atesto de gozo</strong>
                              <p>
                                {request.vacationAttestation === "sim"
                                  ? `Servidor entrou em ferias. Atestado em ${formatDateTimeDisplay(request.vacationAttestedAt)}.`
                                  : request.vacationAttestation === "nao"
                                    ? `Servidor nao gozou as ferias. Atestado em ${formatDateTimeDisplay(request.vacationAttestedAt)}.`
                                    : "Aguardando atesto a partir do inicio do gozo."}
                              </p>
                              {request.vacationAttestationObservation ? (
                                <p>{request.vacationAttestationObservation}</p>
                              ) : null}
                            </section>

                            <section className="approval-note-card">
                              <strong>Requerimento da edicao</strong>
                              <p>{getEditRequestSummary(request)}</p>
                              {request.hasEditDocument ? (
                                <p>
                                  Ultimo arquivo validado em{" "}
                                  {formatDateTimeDisplay(request.editDocumentUploadedAt)}.
                                </p>
                              ) : null}
                              {request.hasEditDocument || request.hasEditRequest ? (
                                <div className="approval-note-actions">
                                  <button
                                    type="button"
                                    className="btn btn-secondary"
                                    onClick={() => setPreviewRequest(request)}
                                  >
                                    <ActionIcon name="view" />
                                    Visualizar requerimento
                                  </button>
                                </div>
                              ) : null}
                            </section>
                          </div>

                          <label className="approval-note-field">
                            <span>Observacao da validacao</span>
                            <input
                              className="inline-input"
                              type="text"
                              value={observations[request.id] ?? request.editObservation ?? ""}
                              onChange={(event) =>
                                setObservations((current) => ({
                                  ...current,
                                  [request.id]: event.target.value,
                                }))
                              }
                              placeholder="Observacao da validacao"
                            />
                          </label>
                        </div>
                      </td>
                    </tr>
                  ) : null}

                  {editingRequestId === request.id ? (
                    <tr>
                      <td colSpan={7}>
                        <EditVacationInlineForm
                          request={request}
                          onCancel={() => setEditingRequestId(null)}
                          onSubmitEdit={handleSubmitEdit}
                        />
                      </td>
                    </tr>
                  ) : null}
                </Fragment>
              ))}
              {visibleRequests.length === 0 ? (
                <tr>
                  <td colSpan={7}>
                    <p className="empty-state">Nenhuma ferias aprovada para exibicao.</p>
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
                <p className="eyebrow">Requerimento de alteracao</p>
                <h3>{previewRequest.employeeName}</h3>
              </div>
              <div className="action-row action-row-inline">
                <button
                  type="button"
                  className="btn btn-secondary btn-icon-only"
                  title="Abrir em nova aba"
                  aria-label="Abrir em nova aba"
                  onClick={() => onOpenEditDocument(previewRequest.id)}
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
                  alt={`Requerimento de alteracao de ${previewRequest.employeeName}`}
                />
              ) : (
                <iframe
                  className="document-preview-frame"
                  src={previewUrl}
                  title={`Requerimento de alteracao de ${previewRequest.employeeName}`}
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
