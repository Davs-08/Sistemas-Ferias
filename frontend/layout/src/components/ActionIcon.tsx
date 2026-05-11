type ActionIconName = "edit" | "approve" | "reject" | "attach" | "print" | "view"

type ActionIconProps = {
  name: ActionIconName
}

const iconMap: Record<ActionIconName, string> = {
  edit: "M4 20h4l10.5-10.5-4-4L4 16v4zm13.7-12.3 1.6-1.6a1 1 0 0 0 0-1.4l-1.9-1.9a1 1 0 0 0-1.4 0l-1.6 1.6 3.3 3.3z",
  approve: "M20 6 9 17l-5-5",
  reject: "M18 6 6 18M6 6l12 12",
  attach: "M8.5 12.5 13 8a3.5 3.5 0 1 1 5 5l-7.5 7.5a5 5 0 0 1-7-7L11 6",
  print: "M7 8V4h10v4M6 17H5a2 2 0 0 1-2-2v-3a3 3 0 0 1 3-3h12a3 3 0 0 1 3 3v3a2 2 0 0 1-2 2h-1M7 14h10v6H7v-6z",
  view: "M2 12s3.5-6 10-6 10 6 10 6-3.5 6-10 6S2 12 2 12zm10 3a3 3 0 1 0 0-6 3 3 0 0 0 0 6z",
}

const ActionIcon = ({ name }: ActionIconProps) => (
  <span className="btn-icon" aria-hidden="true">
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.1" strokeLinecap="round" strokeLinejoin="round">
      <path d={iconMap[name]} />
    </svg>
  </span>
)

export default ActionIcon
