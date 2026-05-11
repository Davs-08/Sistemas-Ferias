import { useMemo, useState } from "react"
import type { VacationRequest } from "../data/vacationData"
import { formatDateDisplay } from "../utils/date"

const FRACTION_OPTIONS = [10, 15, 20]

type EditVacationInlineFormProps = {
  request: VacationRequest
  onCancel: () => void
  onSubmitEdit: (payload: {
    requestId: number
    startDate: string
    daysRequested: number
    file: File
  }) => Promise<void>
}

const calculateEndDatePreview = (startDate: string, daysRequested: number) => {
  if (!startDate) {
    return ""
  }

  const parsedDate = new Date(`${startDate}T00:00:00`)
  if (Number.isNaN(parsedDate.getTime())) {
    return ""
  }

  parsedDate.setDate(parsedDate.getDate() + Math.max(daysRequested - 1, 0))
  return parsedDate.toISOString().slice(0, 10)
}

const EditVacationInlineForm = ({
  request,
  onCancel,
  onSubmitEdit,
}: EditVacationInlineFormProps) => {
  const [startDate, setStartDate] = useState(request.editRequestedStartDate ?? request.startDate)
  const [daysRequested, setDaysRequested] = useState(request.editRequestedDays ?? request.daysRequested)
  const [selectedFile, setSelectedFile] = useState<File | null>(null)
  const [errorMessage, setErrorMessage] = useState("")
  const [isSubmitting, setIsSubmitting] = useState(false)

  const previewEndDate = useMemo(
    () => calculateEndDatePreview(startDate, daysRequested),
    [daysRequested, startDate],
  )

  const handleSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault()

    if (!startDate) {
      setErrorMessage("Informe a nova data de inicio.")
      return
    }

    if (!selectedFile) {
      setErrorMessage("Anexe o requerimento da mudanca para salvar a alteracao.")
      return
    }

    setErrorMessage("")
    setIsSubmitting(true)

    try {
      await onSubmitEdit({
        requestId: request.id,
        startDate,
        daysRequested,
        file: selectedFile,
      })
      onCancel()
    } catch {
      // A notificacao para o usuario acontece na camada da pagina/app.
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <div className="request-edit-shell">
      <form className="form-grid request-edit-grid" onSubmit={handleSubmit}>
        <div className="full-span info-banner">
          <strong>Alteracao de gozo</strong>
          <p>
            Periodo oficial atual: {formatDateDisplay(request.startDate)} ate{" "}
            {formatDateDisplay(request.endDate)} ({request.daysRequested} dia(s))
          </p>
          <p>
            Nova previsao: {formatDateDisplay(startDate)}
            {previewEndDate ? ` ate ${formatDateDisplay(previewEndDate)}` : ""}
            {` (${daysRequested} dia(s))`}
          </p>
          <p>Primeiro anexe o requerimento. A versao assinada pela gerencia sera anexada depois.</p>
        </div>

        <label>
          <span>Nova data</span>
          <input
            type="date"
            value={startDate}
            onChange={(event) => setStartDate(event.target.value)}
            disabled={isSubmitting}
          />
        </label>

        <label>
          <span>Quantidade de dias</span>
          <select
            value={String(daysRequested)}
            onChange={(event) => setDaysRequested(Number(event.target.value))}
            disabled={isSubmitting}
          >
            {FRACTION_OPTIONS.map((option) => (
              <option key={option} value={option}>
                {option} dias
              </option>
            ))}
          </select>
        </label>

        <div className="full-span request-edit-upload">
          <span>Requerimento da mudanca</span>
          <div className="request-edit-upload-row">
            <label className="btn btn-secondary btn-file">
              <span>{selectedFile ? "Trocar requerimento" : "Anexar requerimento"}</span>
              <input
                type="file"
                accept=".pdf,.png,.jpg,.jpeg"
                hidden
                disabled={isSubmitting}
                onChange={(event) => {
                  const file = event.target.files?.[0] ?? null
                  setSelectedFile(file)
                  setErrorMessage("")
                  event.target.value = ""
                }}
              />
            </label>
            <span className="muted request-edit-file-name">
              {selectedFile ? selectedFile.name : "Nenhum arquivo selecionado."}
            </span>
          </div>
        </div>

        {errorMessage ? <p className="full-span warning-text">{errorMessage}</p> : null}

        <div className="full-span action-row action-row-inline request-edit-actions">
          <button type="submit" className="btn btn-primary" disabled={isSubmitting}>
            {isSubmitting ? "Salvando..." : "Salvar alteracao"}
          </button>
          <button type="button" className="btn btn-secondary" onClick={onCancel} disabled={isSubmitting}>
            Cancelar
          </button>
        </div>
      </form>
    </div>
  )
}

export default EditVacationInlineForm
