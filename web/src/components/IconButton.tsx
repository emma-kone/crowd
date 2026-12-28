import type { LucideIcon } from 'lucide-react'

interface Props {
  icon: LucideIcon
  /** Read by screen readers and shown in the tooltip. */
  label: string
  /** Short text shown next to the icon: always, or only on small screens where nothing can be hovered. */
  text?: { value: string; show: 'always' | 'mobile' }
  onClick: () => void
}

export function IconButton({ icon: Icon, label, text, onClick }: Props) {
  const mobileOnly = text?.show === 'mobile'
  return (
    <button
      type="button"
      aria-label={label}
      onClick={onClick}
      className="group relative inline-flex h-11 min-w-11 items-center justify-center gap-2 rounded-lg px-2.5 text-soft transition-colors hover:bg-hover hover:text-ink"
    >
      <Icon aria-hidden size={20} className="flex-none" />
      {text && <span className={mobileOnly ? 'wide:hidden' : ''}>{text.value}</span>}
      {text?.show !== 'always' && (
        <span
          aria-hidden
          className={`pointer-events-none absolute right-0 bottom-full z-40 mb-1.5 rounded-md bg-ink px-2.5 py-1.5 text-sm whitespace-nowrap text-white opacity-0 transition-opacity delay-200 group-focus-visible:opacity-100 pointer-fine:group-hover:opacity-100 ${mobileOnly ? 'max-wide:hidden' : ''}`}
        >
          {label}
        </span>
      )}
    </button>
  )
}
