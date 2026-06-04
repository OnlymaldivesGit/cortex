import { useEffect } from 'react'
import { X } from 'lucide-react'
import { cn } from '@/lib/utils'

export function Dialog({ open, onClose, children }) {
  useEffect(() => {
    const handler = (e) => e.key === 'Escape' && onClose?.()
    window.addEventListener('keydown', handler)
    return () => window.removeEventListener('keydown', handler)
  }, [onClose])

  if (!open) return null

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center">
      <div className="absolute inset-0 bg-black/60 backdrop-blur-sm" onClick={onClose} />
      <div className={cn('relative z-10 w-full max-w-4xl mx-4 max-h-[90vh] flex flex-col rounded-xl border border-zinc-700 bg-zinc-900 shadow-2xl')}>
        {children}
      </div>
    </div>
  )
}

export function DialogHeader({ children, onClose }) {
  return (
    <div className="flex items-center justify-between p-5 border-b border-zinc-800 shrink-0">
      <div>{children}</div>
      {onClose && (
        <button onClick={onClose} className="text-zinc-500 hover:text-zinc-200 transition-colors">
          <X size={18} />
        </button>
      )}
    </div>
  )
}

export function DialogBody({ className, children }) {
  return (
    <div className={cn('overflow-y-auto flex-1 p-5', className)}>
      {children}
    </div>
  )
}

export function DialogFooter({ children }) {
  return (
    <div className="flex items-center gap-2 p-4 border-t border-zinc-800 shrink-0">
      {children}
    </div>
  )
}
