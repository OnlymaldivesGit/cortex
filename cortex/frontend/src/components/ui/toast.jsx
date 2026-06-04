import { createContext, useContext, useState, useCallback } from 'react'
import { X, CheckCircle, AlertCircle } from 'lucide-react'

const ToastContext = createContext(null)

export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([])

  const toast = useCallback(({ title, description, variant = 'default' }) => {
    const id = Date.now()
    setToasts((prev) => [...prev, { id, title, description, variant }])
    setTimeout(() => setToasts((prev) => prev.filter((t) => t.id !== id)), 4000)
  }, [])

  const dismiss = (id) => setToasts((prev) => prev.filter((t) => t.id !== id))

  return (
    <ToastContext.Provider value={toast}>
      {children}
      <div className="fixed bottom-4 right-4 z-50 flex flex-col gap-2 w-80">
        {toasts.map((t) => (
          <div
            key={t.id}
            className={`flex items-start gap-3 p-3 rounded-lg border shadow-lg animate-in slide-in-from-right-4 ${
              t.variant === 'destructive'
                ? 'bg-zinc-900 border-red-500/40'
                : 'bg-zinc-900 border-zinc-700'
            }`}
          >
            {t.variant === 'destructive' ? (
              <AlertCircle size={16} className="text-red-400 mt-0.5 shrink-0" />
            ) : (
              <CheckCircle size={16} className="text-emerald-400 mt-0.5 shrink-0" />
            )}
            <div className="flex-1 min-w-0">
              {t.title && <p className="text-sm font-medium text-zinc-100">{t.title}</p>}
              {t.description && <p className="text-xs text-zinc-400 mt-0.5">{t.description}</p>}
            </div>
            <button onClick={() => dismiss(t.id)} className="text-zinc-500 hover:text-zinc-300 shrink-0">
              <X size={14} />
            </button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  )
}

export function useToast() {
  return useContext(ToastContext)
}
