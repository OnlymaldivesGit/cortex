import { NavLink } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { LayoutDashboard, Zap, Mail, Settings, Activity, ChevronRight } from 'lucide-react'
import { getHealth } from '@/lib/api'
import { cn } from '@/lib/utils'

const NAV = [
  { to: '/', icon: LayoutDashboard, label: 'Dashboard' },
  { to: '/triggers', icon: Zap, label: 'Triggers' },
  { to: '/drafts', icon: Mail, label: 'Drafts' },
  { to: '/icp', icon: Settings, label: 'ICP Config' },
  { to: '/pipeline', icon: Activity, label: 'Pipeline' },
]

export default function Layout({ children }) {
  const { data: health } = useQuery({
    queryKey: ['health'],
    queryFn: getHealth,
    refetchInterval: 30000,
  })

  const dbOk = health?.db?.status === 'ok'
  const redisOk = health?.redis?.status === 'ok'
  const healthy = dbOk && redisOk

  return (
    <div className="flex h-screen overflow-hidden bg-zinc-950">
      {/* Sidebar */}
      <aside className="w-52 shrink-0 flex flex-col border-r border-zinc-800 bg-zinc-950">
        <div className="flex items-center gap-2 px-4 h-14 border-b border-zinc-800">
          <span className="text-sm font-bold tracking-[0.2em] text-zinc-100 uppercase">Cortex</span>
          <ChevronRight size={12} className="text-zinc-600" />
        </div>

        <nav className="flex-1 py-3 px-2 space-y-0.5">
          {NAV.map(({ to, icon: Icon, label }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              className={({ isActive }) =>
                cn(
                  'flex items-center gap-2.5 px-2.5 py-2 rounded-md text-sm transition-colors',
                  isActive
                    ? 'bg-zinc-800 text-zinc-100'
                    : 'text-zinc-500 hover:text-zinc-300 hover:bg-zinc-900'
                )
              }
            >
              <Icon size={15} />
              {label}
            </NavLink>
          ))}
        </nav>

        {/* Health indicator */}
        <div className="px-4 py-3 border-t border-zinc-800">
          <div className="flex items-center gap-2">
            <div className={cn('w-1.5 h-1.5 rounded-full', healthy ? 'bg-emerald-400' : 'bg-red-400')} />
            <span className="text-xs text-zinc-500">{healthy ? 'All systems ok' : 'Degraded'}</span>
          </div>
        </div>
      </aside>

      {/* Main */}
      <main className="flex-1 overflow-y-auto">
        {children}
      </main>
    </div>
  )
}
