import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { getDrafts, approveDraft, discardDraft } from '@/lib/api'
import { useToast } from '@/components/ui/toast'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { statusBg, timeAgo } from '@/lib/utils'
import { CheckCircle, Trash2, Pencil } from 'lucide-react'
import DraftEditor from '@/components/DraftEditor'

const TABS = [
  { label: 'Ready', value: 'ready' },
  { label: 'Flagged', value: 'flagged' },
  { label: 'Approved', value: 'approved' },
  { label: 'All', value: undefined },
]

function ScoreBar({ label, value, max = 5 }) {
  const pct = Math.round(((value ?? 0) / max) * 100)
  return (
    <div className="flex items-center gap-2">
      <span className="text-xs text-zinc-600 w-16 shrink-0">{label}</span>
      <div className="flex-1 h-1 bg-zinc-800 rounded-full overflow-hidden">
        <div
          className="h-full bg-emerald-500/60 rounded-full transition-all"
          style={{ width: `${pct}%` }}
        />
      </div>
      <span className="text-xs font-mono text-zinc-500 w-8 text-right">{value?.toFixed(1)}</span>
    </div>
  )
}

function DraftCard({ draft, onEdit }) {
  const toast = useToast()
  const qc = useQueryClient()

  const approveMutation = useMutation({
    mutationFn: () => approveDraft(draft.draft_id),
    onSuccess: () => { toast({ title: 'Approved' }); qc.invalidateQueries({ queryKey: ['drafts'] }) },
    onError: (e) => toast({ title: 'Error', description: e.message, variant: 'destructive' }),
  })

  const discardMutation = useMutation({
    mutationFn: () => discardDraft(draft.draft_id),
    onSuccess: () => { toast({ title: 'Discarded' }); qc.invalidateQueries({ queryKey: ['drafts'] }) },
    onError: (e) => toast({ title: 'Error', description: e.message, variant: 'destructive' }),
  })

  return (
    <div className="rounded-lg border border-zinc-800 bg-zinc-900 flex flex-col">
      {/* Header */}
      <div className="p-4 border-b border-zinc-800">
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0">
            <p className="font-medium text-zinc-200 text-sm truncate">{draft.company_name}</p>
            <p className="text-xs text-zinc-500">{draft.prospect_name} · {draft.prospect_role ?? '—'}</p>
          </div>
          <Badge className={statusBg(draft.status)}>{draft.status}</Badge>
        </div>
      </div>

      {/* Scores */}
      <div className="px-4 py-2.5 space-y-1.5 border-b border-zinc-800">
        <ScoreBar label="Quality" value={draft.quality_score} />
        <ScoreBar label="Grounding" value={draft.grounding_score} />
      </div>

      {/* Email preview */}
      <div className="p-4 flex-1">
        <p className="text-xs font-medium text-zinc-400 mb-1">{draft.subject}</p>
        <p className="text-xs text-zinc-500 leading-relaxed line-clamp-3">{draft.body}</p>
      </div>

      {/* Footer */}
      <div className="px-4 pb-4 pt-1 flex items-center gap-1.5">
        <Button size="sm" variant="outline" onClick={() => onEdit(draft.draft_id)}>
          <Pencil size={11} /> View / Edit
        </Button>
        {draft.status !== 'approved' && (
          <Button size="sm" variant="ghost" onClick={() => approveMutation.mutate()} disabled={approveMutation.isPending}>
            <CheckCircle size={11} />
          </Button>
        )}
        {draft.status !== 'discarded' && (
          <Button size="sm" variant="ghost" onClick={() => discardMutation.mutate()} disabled={discardMutation.isPending}>
            <Trash2 size={11} />
          </Button>
        )}
        <div className="flex-1" />
        <span className="text-xs text-zinc-700">{timeAgo(draft.created_at)}</span>
      </div>
    </div>
  )
}

export default function Drafts() {
  const [activeTab, setActiveTab] = useState('ready')
  const [editingId, setEditingId] = useState(null)
  const qc = useQueryClient()

  const { data: drafts, isLoading } = useQuery({
    queryKey: ['drafts', activeTab],
    queryFn: () => getDrafts(activeTab),
    refetchInterval: 30000,
  })

  return (
    <div className="p-6 space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-zinc-100">Drafts</h1>
        <p className="text-sm text-zinc-500">Generated outreach emails pending review</p>
      </div>

      <div className="flex gap-1 border-b border-zinc-800">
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

      {isLoading ? (
        <div className="grid grid-cols-3 gap-4">
          {Array.from({ length: 6 }).map((_, i) => (
            <Card key={i}><Skeleton className="h-52 w-full rounded-lg" /></Card>
          ))}
        </div>
      ) : !drafts?.length ? (
        <p className="py-12 text-center text-sm text-zinc-600">No drafts in this category.</p>
      ) : (
        <div className="grid grid-cols-3 gap-4">
          {drafts.map((d) => (
            <DraftCard key={d.draft_id} draft={d} onEdit={setEditingId} />
          ))}
        </div>
      )}

      {editingId && (
        <DraftEditor
          draftId={editingId}
          onClose={() => setEditingId(null)}
          onAction={() => qc.invalidateQueries({ queryKey: ['drafts'] })}
        />
      )}
    </div>
  )
}
