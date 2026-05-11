export const formatDateDisplay = (value?: string | null) => {
  if (!value) {
    return "--"
  }

  const [year, month, day] = value.split("-")

  if (!year || !month || !day) {
    return value
  }

  return `${day}/${month}/${year}`
}

export const formatMonthYearDisplay = (value?: string | null) => {
  if (!value) {
    return "--"
  }

  const [year, month] = value.split("-")

  if (!year || !month) {
    return value
  }

  return `${month}/${year}`
}
