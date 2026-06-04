import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { getTriggers, getDrafts, runPipeline } from '@/lib/api'
import { useToast } from '@/components/ui/toast'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { scoreBg, statusBg, fmtDate, timeAgo } from '@/lib/utils'
import { Zap, Mail, CheckCircle, Flame, Play } from 'lucide-react'

function StatCard({ title, value, icon: Icon, accent }) {
  return (
    <Card>
      <CardContent className="pt-4">
        <div className="flex items-start justify-between">
          <div>
            <p className="text-xs text-zinc-500 uppercase tracking-wider mb-1">{title}</p>
            <p className={`text-3xl font-bold font-mono ${accent ?? 'text-zinc-100'}`}>{value ?? '—'}</p>
          </div>
          <div className="p-2 rounded-md bg-zinc-800">
            <Icon size={16} className="text-zinc-400" />
          </div>
        </div>
      </CardContent>
    </Card>
  )
}

export default function Dashboard() {
  const toast = useToast()
  const qc = useQueryClient()

  const { data: triggers, isLoading: tLoading } = useQuery({
    queryKey: ['triggers'],
    queryFn: () => getTriggers(),
    refetchInterval: 30000,
  })
  const { data: drafts, isLoading: dLoading } = useQuery({
    queryKey: ['drafts'],
    queryFn: () => getDrafts(),
    refetchInterval: 30000,
  })

  const runMutation = useMutation({
    mutationFn: () => runPipeline(),
    onSuccess: (data) => {
      toast({ title: 'Pipeline triggered', description: `Task ID: ${data.task_id}` })
      qc.invalidateQueries({ queryKey: ['triggers'] })
    },
    onError: (e) => toast({ title: 'Error', description: e.message, variant: 'destructive' }),
  })

  const today = new Date().toDateString()
  const triggersToday = triggers?.filter((t) => new Date(t.created_at).toDateString() === today).length ?? 0
  const hotLeads = triggers?.filter((t) => (t.final_score ?? 0) >= 8).length ?? 0
  const draftsReady = drafts?.filter((d) => d.status === 'ready').length ?? 0
  const draftsApproved = drafts?.filter((d) => d.status === 'approved').length ?? 0
  const recent = [...(triggers ?? [])].slice(0, 10)

  return (
    <div className="p-6 space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-lg font-semibold text-zinc-100">Dashboard</h1>
          <p className="text-sm text-zinc-500">Signal intelligence overview</p>
        </div>
        <Button variant="emerald" onClick={() => runMutation.mutate()} disabled={runMutation.isPending}>
          <Play size={14} />
          {runMutation.isPending ? 'Queuing…' : 'Run Pipeline Now'}
        </Button>
      </div>

      {/* Stat cards */}
      <div className="grid grid-cols-4 gap-4">
        {tLoading ? (
          Array.from({ length: 4 }).map((_, i) => (
            <Card key={i}><CardContent className="pt-4"><Skeleton className="h-12 w-full" /></CardContent></Card>
          ))
        ) : (
          <>
            <StatCard title="Triggers Today" value={triggersToday} icon={Zap} />
            <StatCard title="Hot Leads (≥8)" value={hotLeads} icon={Flame} accent="text-emerald-400" />
            <StatCard title="Drafts Ready" value={draftsReady} icon={Mail} />
            <StatCard title="Approved" value={draftsApproved} icon={CheckCircle} accent="text-blue-400" />
          </>
        )}
      </div>

      {/* Recent activity */}
      <Card>
        <CardHeader><CardTitle>Recent Triggers</CardTitle></CardHeader>
        <CardContent className="p-0">
          {tLoading ? (
            <div className="p-4 space-y-3">
              {Array.from({ length: 5 }).map((_, i) => <Skeleton key={i} className="h-10 w-full" />)}
            </div>
          ) : recent.length === 0 ? (
            <p className="p-6 text-center text-sm text-zinc-600">No triggers yet. Run the pipeline to start.</p>
          ) : (
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-zinc-800">
                  {['Company', 'Signals', 'Score', 'Status', 'When'].map((h) => (
                    <th key={h} className="text-left px-4 py-2.5 text-xs font-medium text-zinc-500 uppercase tracking-wider">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {recent.map((t) => (
                  <tr key={t.trigger_id} className="border-b border-zinc-800/50 hover:bg-zinc-800/30 transition-colors">
                    <td className="px-4 py-3">
                      <p className="font-medium text-zinc-200">{t.canonical_name}</p>
                      <p className="text-xs text-zinc-600">{t.canonical_domain}</p>
                    </td>
                    <td className="px-4 py-3 text-zinc-400">{t.signal_count}</td>
                    <td className="px-4 py-3">
                      {t.final_score != null ? (
                        <Badge className={scoreBg(t.final_score)}>{t.final_score.toFixed(1)}</Badge>
                      ) : <span className="text-zinc-600">—</span>}
                    </td>
                    <td className="px-4 py-3">
                      <Badge className={statusBg(t.status)}>{t.status}</Badge>
                    </td>
                    <td className="px-4 py-3 text-zinc-500 text-xs">{timeAgo(t.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </CardContent>
      </Card>
    </div>
  )
}
