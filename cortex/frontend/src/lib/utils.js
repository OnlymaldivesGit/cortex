import { clsx } from 'clsx'
import { twMerge } from 'tailwind-merge'

export function cn(...inputs) {
  return twMerge(clsx(inputs))
}

export function scoreColor(score) {
  if (score == null) return 'text-zinc-500'
  if (score >= 8) return 'text-emerald-400'
  if (score >= 6) return 'text-yellow-400'
  return 'text-zinc-400'
}

export function scoreBg(score) {
  if (score == null) return 'bg-zinc-800 text-zinc-400'
  if (score >= 8) return 'bg-emerald-400/10 text-emerald-400 border-emerald-400/20'
  if (score >= 6) return 'bg-yellow-400/10 text-yellow-400 border-yellow-400/20'
  return 'bg-zinc-800 text-zinc-400 border-zinc-700'
}

export function statusBg(status) {
  const map = {
    pending: 'bg-blue-400/10 text-blue-400 border-blue-400/20',
    scored: 'bg-purple-400/10 text-purple-400 border-purple-400/20',
    generating: 'bg-yellow-400/10 text-yellow-400 border-yellow-400/20',
    drafted: 'bg-emerald-400/10 text-emerald-400 border-emerald-400/20',
    flagged: 'bg-red-400/10 text-red-400 border-red-400/20',
    discarded: 'bg-zinc-800 text-zinc-500 border-zinc-700',
    ready: 'bg-emerald-400/10 text-emerald-400 border-emerald-400/20',
    approved: 'bg-blue-400/10 text-blue-400 border-blue-400/20',
  }
  return map[status] ?? 'bg-zinc-800 text-zinc-400 border-zinc-700'
}

export function fmtDate(iso) {
  if (!iso) return '—'
  return new Date(iso).toLocaleString('en-US', {
    month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit',
  })
}

export function timeAgo(iso) {
  if (!iso) return '—'
  const seconds = Math.floor((Date.now() - new Date(iso)) / 1000)
  if (seconds < 60) return `${seconds}s ago`
  if (seconds < 3600) return `${Math.floor(seconds / 60)}m ago`
  if (seconds < 86400) return `${Math.floor(seconds / 3600)}h ago`
  return `${Math.floor(seconds / 86400)}d ago`
}
