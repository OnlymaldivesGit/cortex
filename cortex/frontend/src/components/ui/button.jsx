import { cn } from '@/lib/utils'

const variants = {
  default: 'bg-zinc-100 text-zinc-900 hover:bg-zinc-200',
  ghost: 'text-zinc-400 hover:text-zinc-100 hover:bg-zinc-800',
  outline: 'border border-zinc-700 text-zinc-300 hover:bg-zinc-800 hover:text-zinc-100',
  danger: 'border border-red-500/30 text-red-400 hover:bg-red-400/10',
  emerald: 'bg-emerald-500 text-zinc-900 hover:bg-emerald-400 font-semibold',
}

const sizes = {
  sm: 'px-2.5 py-1 text-xs',
  md: 'px-3 py-1.5 text-sm',
  lg: 'px-4 py-2 text-sm',
}

export function Button({ className, variant = 'default', size = 'md', disabled, children, ...props }) {
  return (
    <button
      disabled={disabled}
      className={cn(
        'inline-flex items-center gap-1.5 rounded-md transition-colors cursor-pointer',
        'disabled:opacity-40 disabled:cursor-not-allowed',
        variants[variant],
        sizes[size],
        className
      )}
      {...props}
    >
      {children}
    </button>
  )
}
