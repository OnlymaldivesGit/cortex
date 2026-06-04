import { useState, useEffect } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { getPipelineStatus, runPipeline } from '@/lib/api'
import { useToast } from '@/components/ui/toast'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { fmtDate } from '@/lib/utils'
import { Play, Activity, Server, Clock } from 'lucide-react'

const LOG_KEY = 'cortex_pipeline_runs'
const MAX_LOGS = 20

function loadLogs() {
  try { return JSON.parse(localStorage.getItem(LOG_KEY) ?? '[]') } catch { return [] }
}
function saveLogs(logs) {
  localStorage.setItem(LOG_KEY, JSON.stringify(logs.slice(0, MAX_LOGS)))
}

export default function Pipeline() {
  const toast = useToast()
  const [logs, setLogs] = useState(loadLogs)

  const { data: status, isLoading } = useQuery({
    queryKey: ['pipeline-status'],
    queryFn: getPipelineStatus,
    refetchInterval: 10000,
  })

  const runMutation = useMutation({
    mutationFn: () => runPipeline(),
    onSuccess: (data) => {
      const entry = { task_id: data.task_id, triggered_at: new Date().toISOString(), status: 'queued' }
      const updated = [entry, ...logs]
      setLogs(updated)
      saveLogs(updated)
      toast({ title: 'Pipeline triggered', description: `Task: ${data.task_id}` })
    },
    onError: (e) => toast({ title: 'Error', description: e.message, variant: 'destructive' }),
  })

  const workerCount = status?.workers?.worker_count ?? 0
  const activeTasks = status?.workers?.active_tasks ?? 0

  return (
    <div className="p-6 space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-lg font-semibold text-zinc-100">Pipeline</h1>
          <p className="text-sm text-zinc-500">Manage ingestion and generation pipeline runs</p>
        </div>
        <Button variant="emerald" onClick={() => runMutation.mutate()} disabled={runMutation.isPending}>
          <Play size={14} />
          {runMutation.isPending ? 'Triggering…' : 'Run Pipeline Now'}
        </Button>
      </div>

      <div className="grid grid-cols-3 gap-4">
        <Card>
          <CardContent className="pt-4">
            <div className="flex items-start justify-between">
              <div>
                <p className="text-xs text-zinc-500 uppercase tracking-wider mb-1">Workers Online</p>
                {isLoading ? <Skeleton className="h-8 w-12" /> : (
                  <p className={`text-3xl font-bold font-mono ${workerCount > 0 ? 'text-emerald-400' : 'text-red-400'}`}>
                    {workerCount}
                  </p>
                )}
              </div>
              <div className="p-2 rounded-md bg-zinc-800"><Server size={16} className="text-zinc-400" /></div>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="pt-4">
            <div className="flex items-start justify-between">
              <div>
                <p className="text-xs text-zinc-500 uppercase tracking-wider mb-1">Active Tasks</p>
                {isLoading ? <Skeleton className="h-8 w-12" /> : (
                  <p className="text-3xl font-bold font-mono text-zinc-100">{activeTasks}</p>
                )}
              </div>
              <div className="p-2 rounded-md bg-zinc-800"><Activity size={16} className="text-zinc-400" /></div>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="pt-4">
            <div className="flex items-start justify-between">
              <div>
                <p className="text-xs text-zinc-500 uppercase tracking-wider mb-1">Queue Depth</p>
                {isLoading ? <Skeleton className="h-8 w-12" /> : (
                  <p className="text-3xl font-bold font-mono text-zinc-100">
                    {status?.queue_depth === -1 ? '?' : status?.queue_depth ?? 0}
                  </p>
                )}
              </div>
              <div className="p-2 rounded-md bg-zinc-800"><Clock size={16} className="text-zinc-400" /></div>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Worker names */}
      {status?.workers?.worker_names?.length > 0 && (
        <Card>
          <CardHeader><CardTitle>Active Workers</CardTitle></CardHeader>
          <CardContent>
            <div className="space-y-1">
              {status.workers.worker_names.map((name) => (
                <div key={name} className="flex items-center gap-2">
                  <div className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
                  <span className="text-xs font-mono text-zinc-400">{name}</span>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      )}

      {/* Next scheduled */}
      <Card>
        <CardHeader><CardTitle>Schedule</CardTitle></CardHeader>
        <CardContent>
          <div className="text-sm text-zinc-400 space-y-1">
            <div className="flex gap-3">
              <span className="text-zinc-600 w-36">Ingestion cadence</span>
              <span>Every 6 hours via Celery Beat</span>
            </div>
            <div className="flex gap-3">
              <span className="text-zinc-600 w-36">Beat schedule</span>
              <span className="font-mono text-xs">cron: 0 */6 * * *</span>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Run log */}
      <Card>
        <CardHeader><CardTitle>Run Log (local session)</CardTitle></CardHeader>
        <CardContent className="p-0">
          {logs.length === 0 ? (
            <p className="p-4 text-sm text-zinc-600">No runs triggered this session.</p>
          ) : (
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-zinc-800">
                  {['Triggered At', 'Task ID', 'Status'].map((h) => (
                    <th key={h} className="text-left px-4 py-2.5 text-xs font-medium text-zinc-500 uppercase tracking-wider">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {logs.map((log, i) => (
                  <tr key={i} className="border-b border-zinc-800/50">
                    <td className="px-4 py-2.5 text-xs text-zinc-400">{fmtDate(log.triggered_at)}</td>
                    <td className="px-4 py-2.5 font-mono text-xs text-zinc-500 truncate max-w-xs">{log.task_id}</td>
                    <td className="px-4 py-2.5">
                      <span className="text-xs text-zinc-500 bg-zinc-800 px-2 py-0.5 rounded">{log.status}</span>
                    </td>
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
