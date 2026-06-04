import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { getTriggers, regenerateTrigger, discardTrigger } from '@/lib/api'
import { useToast } from '@/components/ui/toast'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { scoreBg, statusBg, timeAgo } from '@/lib/utils'
import { ChevronDown, ChevronRight, RotateCcw, Trash2, ExternalLink } from 'lucide-react'

const TABS = [
  { label: 'All', value: undefined },
  { label: 'Hot', value: 'scored' },
  { label: 'Pending', value: 'pending' },
  { label: 'Discarded', value: 'discarded' },
]

const SIGNAL_ICONS = {
  new_repo: '⬡',
  model_upload: '◈',
  job_post: '◉',
  funding: '$',
  news: '◆',
}

function ExpandedSignals({ signals }) {
  if (!signals?.length) return <p className="text-xs text-zinc-600 p-3">No signals loaded.</p>
  return (
    <div className="divide-y divide-zinc-800">
      {signals.map((s, i) => (
        <div key={i} className="flex gap-3 p-3">
          <span className="text-zinc-600 font-mono text-xs mt-0.5 w-4 shrink-0">
            {SIGNAL_ICONS[s.signal_type] ?? '·'}
          </span>
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2 mb-0.5">
              <span className="text-xs text-zinc-500 font-mono">{s.signal_type}</span>
              <span className="text-xs text-zinc-700">·</span>
              <span className="text-xs text-zinc-600">{s.source}</span>
              <span className="text-xs text-zinc-700">·</span>
              <span className="text-xs text-zinc-600">{timeAgo(s.detected_at)}</span>
            </div>
            <p className="text-xs text-zinc-300 leading-relaxed">{s.signal_detail}</p>
            {s.source_url && (
              <a href={s.source_url} target="_blank" rel="noreferrer"
                className="flex items-center gap-1 text-xs text-zinc-600 hover:text-zinc-400 mt-1 truncate">
                <ExternalLink size={10} />
                {s.source_url}
              </a>
            )}
          </div>
        </div>
      ))}
    </div>
  )
}

function TriggerRow({ trigger, expanded, onToggle }) {
  const toast = useToast()
  const qc = useQueryClient()

  const regenMutation = useMutation({
    mutationFn: () => regenerateTrigger(trigger.trigger_id),
    onSuccess: () => { toast({ title: 'Regenerating…' }); qc.invalidateQueries({ queryKey: ['triggers'] }) },
    onError: (e) => toast({ title: 'Error', description: e.message, variant: 'destructive' }),
  })

  const discardMutation = useMutation({
    mutationFn: () => discardTrigger(trigger.trigger_id),
    onSuccess: () => { toast({ title: 'Discarded' }); qc.invalidateQueries({ queryKey: ['triggers'] }) },
    onError: (e) => toast({ title: 'Error', description: e.message, variant: 'destructive' }),
  })

  const freshnessWidth = Math.round((trigger.composite_freshness ?? 0) * 100)

  return (
    <>
      <tr
        className="border-b border-zinc-800/50 hover:bg-zinc-800/20 cursor-pointer transition-colors"
        onClick={onToggle}
      >
        <td className="px-4 py-3 w-6">
          <span className="text-zinc-600">
            {expanded ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
          </span>
        </td>
        <td className="px-4 py-3">
          <p className="font-medium text-zinc-200 text-sm">{trigger.canonical_name}</p>
          <p className="text-xs text-zinc-600">{trigger.canonical_domain}</p>
        </td>
        <td className="px-4 py-3">
          <div className="flex items-center gap-1.5">
            <span className="text-sm text-zinc-300 font-mono">{trigger.signal_count}</span>
            <div className="flex gap-0.5">
              {trigger.signals?.map((s, i) => (
                <span key={i} className="text-xs text-zinc-600" title={s.signal_type}>
                  {SIGNAL_ICONS[s.signal_type] ?? '·'}
                </span>
              ))}
            </div>
          </div>
        </td>
        <td className="px-4 py-3">
          {trigger.final_score != null ? (
            <Badge className={scoreBg(trigger.final_score)}>{trigger.final_score.toFixed(1)}</Badge>
          ) : <span className="text-zinc-600 text-sm">—</span>}
        </td>
        <td className="px-4 py-3 w-28">
          <div className="flex items-center gap-2">
            <div className="flex-1 h-1 bg-zinc-800 rounded-full overflow-hidden">
              <div
                className="h-full bg-emerald-500/60 rounded-full"
                style={{ width: `${freshnessWidth}%` }}
              />
            </div>
            <span className="text-xs text-zinc-600 font-mono w-7 text-right">{freshnessWidth}%</span>
          </div>
        </td>
        <td className="px-4 py-3">
          <Badge className={statusBg(trigger.status)}>{trigger.status}</Badge>
        </td>
        <td className="px-4 py-3 text-xs text-zinc-600">{timeAgo(trigger.created_at)}</td>
        <td className="px-4 py-3" onClick={(e) => e.stopPropagation()}>
          <div className="flex items-center gap-1">
            {trigger.status !== 'discarded' && (
              <>
                <Button size="sm" variant="ghost" onClick={() => regenMutation.mutate()} disabled={regenMutation.isPending}>
                  <RotateCcw size={12} />
                </Button>
                <Button size="sm" variant="ghost" onClick={() => discardMutation.mutate()} disabled={discardMutation.isPending}>
                  <Trash2 size={12} />
                </Button>
              </>
            )}
          </div>
        </td>
      </tr>
      {expanded && (
        <tr className="bg-zinc-950/60">
          <td colSpan={8} className="px-8 pb-2">
            <ExpandedSignals signals={trigger.signals} />
          </td>
        </tr>
      )}
    </>
  )
}

export default function Triggers() {
  const [activeTab, setActiveTab] = useState(undefined)
  const [expanded, setExpanded] = useState(null)

  const { data: triggers, isLoading } = useQuery({
    queryKey: ['triggers', activeTab],
    queryFn: () => getTriggers(activeTab),
    refetchInterval: 30000,
  })

  const toggle = (id) => setExpanded((prev) => (prev === id ? null : id))

  return (
    <div className="p-6 space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-zinc-100">Triggers</h1>
        <p className="text-sm text-zinc-500">Company signals detected by the ingestion pipeline</p>
      </div>

      {/* Filter tabs */}
      <div className="flex gap-1 border-b border-zinc-800 pb-0">
        {TABS.map((tab) => (
          <button
            key={tab.label}
            onClick={() => setActiveTab(tab.value)}
            className={`px-3 py-2 text-sm transition-colors ${
              activeTab === tab.value
                ? 'text-zinc-100 border-b-2 border-zinc-100 -mb-px'
                : 'text-zinc-500 hover:text-zinc-300'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      <Card>
        <CardContent className="p-0">
          {isLoading ? (
            <div className="p-4 space-y-3">
              {Array.from({ length: 6 }).map((_, i) => <Skeleton key={i} className="h-12 w-full" />)}
            </div>
          ) : !triggers?.length ? (
            <p className="p-8 text-center text-sm text-zinc-600">No triggers found.</p>
          ) : (
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-zinc-800">
                  <th className="w-6" />
                  {['Company', 'Signals', 'Score', 'Freshness', 'Status', 'When', 'Actions'].map((h) => (
                    <th key={h} className="text-left px-4 py-2.5 text-xs font-medium text-zinc-500 uppercase tracking-wider">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {triggers.map((t) => (
                  <TriggerRow
                    key={t.trigger_id}
                    trigger={t}
                    expanded={expanded === t.trigger_id}
                    onToggle={() => toggle(t.trigger_id)}
                  />
                ))}
              </tbody>
            </table>
          )}
        </CardContent>
      </Card>
    </div>
  )
}
