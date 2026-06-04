import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { getDraft, updateDraft, approveDraft, discardDraft, regenerateTrigger } from '@/lib/api'
import { useToast } from '@/components/ui/toast'
import { Dialog, DialogHeader, DialogBody, DialogFooter } from '@/components/ui/dialog'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Skeleton } from '@/components/ui/skeleton'
import { statusBg, fmtDate, timeAgo } from '@/lib/utils'
import { CheckCircle, Trash2, RotateCcw, AlignLeft } from 'lucide-react'

export default function DraftEditor({ draftId, onClose, onAction }) {
  const toast = useToast()
  const qc = useQueryClient()
  const [subject, setSubject] = useState(null)
  const [body, setBody] = useState(null)

  const { data: draft, isLoading } = useQuery({
    queryKey: ['draft', draftId],
    queryFn: () => getDraft(draftId),
    enabled: !!draftId,
    onSuccess: (d) => {
      if (subject === null) setSubject(d.subject)
      if (body === null) setBody(d.body)
    },
  })

  const currentBody = body ?? draft?.body ?? ''
  const currentSubject = subject ?? draft?.subject ?? ''
  const wordCount = currentBody.trim().split(/\s+/).filter(Boolean).length

  const saveMutation = useMutation({
    mutationFn: () => updateDraft(draftId, { subject: currentSubject, body: currentBody }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['drafts'] }),
  })

  const approveMutation = useMutation({
    mutationFn: async () => {
      await updateDraft(draftId, { subject: currentSubject, body: currentBody })
      return approveDraft(draftId)
    },
    onSuccess: () => {
      toast({ title: 'Draft approved', description: 'Email marked as approved.' })
      qc.invalidateQueries({ queryKey: ['drafts'] })
      onAction?.()
      onClose()
    },
    onError: (e) => toast({ title: 'Error', description: e.message, variant: 'destructive' }),
  })

  const discardMutation = useMutation({
    mutationFn: () => discardDraft(draftId),
    onSuccess: () => {
      toast({ title: 'Draft discarded' })
      qc.invalidateQueries({ queryKey: ['drafts'] })
      onAction?.()
      onClose()
    },
    onError: (e) => toast({ title: 'Error', description: e.message, variant: 'destructive' }),
  })

  const regenMutation = useMutation({
    mutationFn: () => regenerateTrigger(draft?.trigger_id),
    onSuccess: () => {
      toast({ title: 'Regenerating…', description: 'Trigger queued for re-generation.' })
      onClose()
    },
    onError: (e) => toast({ title: 'Error', description: e.message, variant: 'destructive' }),
  })

  return (
    <Dialog open={!!draftId} onClose={onClose}>
      <DialogHeader onClose={onClose}>
        <div>
          <p className="text-xs text-zinc-500 uppercase tracking-wider mb-0.5">Draft Editor</p>
          <h2 className="text-base font-semibold text-zinc-100">
            {draft?.company_name ?? '…'} — {draft?.prospect_role ?? ''}
          </h2>
        </div>
      </DialogHeader>

      <DialogBody className="grid grid-cols-2 gap-5">
        {isLoading ? (
          <>
            <div className="space-y-3">
              <Skeleton className="h-4 w-24" />
              <Skeleton className="h-32 w-full" />
            </div>
            <div className="space-y-3">
              <Skeleton className="h-4 w-24" />
              <Skeleton className="h-32 w-full" />
            </div>
          </>
        ) : (
          <>
            {/* Left: trigger context */}
            <div className="space-y-4">
              <div>
                <p className="text-xs font-medium text-zinc-500 uppercase tracking-wider mb-2">Signal Context</p>
                <div className="space-y-2">
                  {draft?.signals?.map((s, i) => (
                    <div key={i} className="rounded-md border border-zinc-800 bg-zinc-950 p-2.5">
                      <div className="flex items-center gap-2 mb-1">
                        <span className="text-xs font-mono text-zinc-500">{s.signal_type}</span>
                        <span className="text-xs text-zinc-600">·</span>
                        <span className="text-xs text-zinc-600">{timeAgo(s.detected_at)}</span>
                      </div>
                      <p className="text-xs text-zinc-300 leading-relaxed">{s.signal_detail}</p>
                      {s.source_url && (
                        <a href={s.source_url} target="_blank" rel="noreferrer"
                          className="text-xs text-zinc-600 hover:text-zinc-400 truncate block mt-1">
                          {s.source_url}
                        </a>
                      )}
                    </div>
                  ))}
                </div>
              </div>

              <div>
                <p className="text-xs font-medium text-zinc-500 uppercase tracking-wider mb-2">Hook Used</p>
                <div className="rounded-md border border-zinc-800 bg-zinc-950 p-2.5">
                  <div className="flex gap-1.5 items-start">
                    <AlignLeft size={12} className="text-emerald-400 mt-0.5 shrink-0" />
                    <p className="text-xs text-zinc-300 leading-relaxed">{draft?.hook_used}</p>
                  </div>
                </div>
              </div>

              <div className="flex gap-3 text-xs">
                <div>
                  <span className="text-zinc-500">Quality</span>
                  <span className="ml-1.5 font-mono text-zinc-300">{draft?.quality_score?.toFixed(1)}/5</span>
                </div>
                <div>
                  <span className="text-zinc-500">Grounding</span>
                  <span className="ml-1.5 font-mono text-zinc-300">{draft?.grounding_score?.toFixed(1)}/5</span>
                </div>
                <div>
                  <Badge className={statusBg(draft?.status)}>{draft?.status}</Badge>
                </div>
              </div>
            </div>

            {/* Right: editable email */}
            <div className="space-y-3">
              <div>
                <label className="text-xs font-medium text-zinc-500 uppercase tracking-wider">Subject</label>
                <input
                  value={currentSubject}
                  onChange={(e) => setSubject(e.target.value)}
                  className="mt-1.5 w-full rounded-md border border-zinc-700 bg-zinc-950 px-3 py-2 text-sm text-zinc-100 placeholder:text-zinc-600 focus:outline-none focus:border-zinc-500"
                />
              </div>
              <div>
                <div className="flex items-center justify-between mb-1.5">
                  <label className="text-xs font-medium text-zinc-500 uppercase tracking-wider">Body</label>
                  <span className={`text-xs font-mono ${wordCount > 80 ? 'text-red-400' : 'text-zinc-500'}`}>
                    {wordCount}/80 words
                  </span>
                </div>
                <textarea
                  value={currentBody}
                  onChange={(e) => setBody(e.target.value)}
                  rows={12}
                  className="w-full rounded-md border border-zinc-700 bg-zinc-950 px-3 py-2 text-sm text-zinc-100 leading-relaxed resize-none focus:outline-none focus:border-zinc-500"
                />
              </div>
            </div>
          </>
        )}
      </DialogBody>

      <DialogFooter>
        <Button variant="emerald" onClick={() => approveMutation.mutate()} disabled={approveMutation.isPending}>
          <CheckCircle size={14} />
          {approveMutation.isPending ? 'Approving…' : 'Approve'}
        </Button>
        <Button variant="ghost" onClick={() => regenMutation.mutate()} disabled={regenMutation.isPending}>
          <RotateCcw size={14} />
          Regenerate
        </Button>
        <div className="flex-1" />
        <Button variant="danger" onClick={() => discardMutation.mutate()} disabled={discardMutation.isPending}>
          <Trash2 size={14} />
          Discard
        </Button>
      </DialogFooter>
    </Dialog>
  )
}
