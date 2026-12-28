import type { LucideIcon } from 'lucide-react'
import type { ComponentProps } from 'react'

const LOOKS = {
  dark: 'bg-ink text-white font-semibold hover:bg-deep-line',
  lit: 'bg-lit text-ink font-semibold hover:bg-[#ffcb63]',
  outline: 'border border-line bg-white hover:border-ink',
}

interface Props extends ComponentProps<'button'> {
  look: keyof typeof LOOKS
  icon?: LucideIcon
}

export function Button({ look, icon: Icon, className = '', children, ...props }: Props) {
  return (
    <button
      type="button"
      className={`inline-flex min-h-11 items-center justify-center gap-2 rounded-lg px-4 transition-colors disabled:cursor-default disabled:opacity-60 ${LOOKS[look]} ${className}`}
      {...props}
    >
      {Icon && <Icon aria-hidden size={18} className="flex-none" />}
      {children}
    </button>
  )
}
