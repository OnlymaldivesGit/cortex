import { useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { getICP, createICP, updateICP } from '@/lib/api'
import { useToast } from '@/components/ui/toast'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { X, Plus } from 'lucide-react'

const COMPANY_SIZES = ['1-10', '11-50', '51-200', '201-500', '500+']
const GEOS = ['US', 'Europe', 'APAC', 'CA', 'GB', 'DE', 'FR', 'IN', 'AU', 'SG', 'INTL']

function ChipInput({ label, value, onChange }) {
  const [input, setInput] = useState('')

  const add = () => {
    const trimmed = input.trim()
    if (trimmed && !value.includes(trimmed)) {
      onChange([...value, trimmed])
    }
    setInput('')
  }

  const remove = (item) => onChange(value.filter((v) => v !== item))

  return (
    <div>
      <label className="block text-xs font-medium text-zinc-400 uppercase tracking-wider mb-2">{label}</label>
      <div className="min-h-10 flex flex-wrap gap-1.5 p-2 rounded-md border border-zinc-700 bg-zinc-950 mb-2">
        {value.map((item) => (
          <span key={item} className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-zinc-800 text-xs text-zinc-300 border border-zinc-700">
            {item}
            <button onClick={() => remove(item)} className="text-zinc-500 hover:text-zinc-300"><X size={10} /></button>
          </span>
        ))}
      </div>
      <div className="flex gap-2">
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && (e.preventDefault(), add())}
          placeholder={`Add ${label.toLowerCase()}…`}
          className="flex-1 rounded-md border border-zinc-700 bg-zinc-950 px-3 py-1.5 text-sm text-zinc-100 placeholder:text-zinc-600 focus:outline-none focus:border-zinc-500"
        />
        <Button size="sm" variant="outline" onClick={add}><Plus size={12} /></Button>
      </div>
    </div>
  )
}

function MultiSelect({ label, options, value, onChange }) {
  const toggle = (opt) =>
    value.includes(opt) ? onChange(value.filter((v) => v !== opt)) : onChange([...value, opt])

  return (
    <div>
      <label className="block text-xs font-medium text-zinc-400 uppercase tracking-wider mb-2">{label}</label>
      <div className="flex flex-wrap gap-1.5">
        {options.map((opt) => (
          <button
            key={opt}
            onClick={() => toggle(opt)}
            className={`px-2.5 py-1 rounded-md text-xs border transition-colors ${
              value.includes(opt)
                ? 'bg-emerald-400/10 border-emerald-400/30 text-emerald-400'
                : 'bg-zinc-900 border-zinc-700 text-zinc-500 hover:text-zinc-300'
            }`}
          >
            {opt}
          </button>
        ))}
      </div>
    </div>
  )
}

const DEFAULT_FORM = {
  customer_id: 'default',
  target_company_sizes: [],
  target_roles: [],
  target_tech_stack: [],
  excluded_domains: [],
  target_geos: [],
}

export default function ICPConfig() {
  const toast = useToast()
  const [form, setForm] = useState(DEFAULT_FORM)
  const [loaded, setLoaded] = useState(false)
  const [customerId, setCustomerId] = useState('default')

  const { isLoading, refetch } = useQuery({
    queryKey: ['icp', customerId],
    queryFn: () => getICP(customerId),
    retry: false,
    onSuccess: (data) => { setForm({ ...data }); setLoaded(true) },
    onError: () => { setForm({ ...DEFAULT_FORM, customer_id: customerId }); setLoaded(false) },
  })

  const set = (key) => (val) => setForm((f) => ({ ...f, [key]: val }))

  const saveMutation = useMutation({
    mutationFn: () => loaded ? updateICP(customerId, form) : createICP(form),
    onSuccess: () => {
      toast({ title: 'ICP config saved' })
      setLoaded(true)
      refetch()
    },
    onError: (e) => toast({ title: 'Error', description: e.message, variant: 'destructive' }),
  })

  return (
    <div className="p-6 space-y-6">
      <div>
        <h1 className="text-lg font-semibold text-zinc-100">ICP Config</h1>
        <p className="text-sm text-zinc-500">Define your ideal customer profile for scoring</p>
      </div>

      <div className="max-w-2xl space-y-5">
        <Card>
          <CardHeader><CardTitle>Customer</CardTitle></CardHeader>
          <CardContent>
            <div className="flex gap-3">
              <input
                value={customerId}
                onChange={(e) => setCustomerId(e.target.value)}
                placeholder="customer_id"
                className="flex-1 rounded-md border border-zinc-700 bg-zinc-950 px-3 py-1.5 text-sm text-zinc-100 placeholder:text-zinc-600 focus:outline-none focus:border-zinc-500"
              />
              <Button variant="outline" onClick={() => refetch()}>Load</Button>
            </div>
            {isLoading && <Skeleton className="h-4 w-32 mt-2" />}
          </CardContent>
        </Card>

        <Card>
          <CardHeader><CardTitle>Company Sizes</CardTitle></CardHeader>
          <CardContent>
            <MultiSelect
              label="Target headcount ranges"
              options={COMPANY_SIZES}
              value={form.target_company_sizes}
              onChange={set('target_company_sizes')}
            />
          </CardContent>
        </Card>

        <Card>
          <CardHeader><CardTitle>Target Roles</CardTitle></CardHeader>
          <CardContent>
            <ChipInput label="Roles to target" value={form.target_roles} onChange={set('target_roles')} />
          </CardContent>
        </Card>

        <Card>
          <CardHeader><CardTitle>Tech Stack</CardTitle></CardHeader>
          <CardContent>
            <ChipInput label="Technologies" value={form.target_tech_stack} onChange={set('target_tech_stack')} />
          </CardContent>
        </Card>

        <Card>
          <CardHeader><CardTitle>Geographies</CardTitle></CardHeader>
          <CardContent>
            <MultiSelect
              label="Target geos"
              options={GEOS}
              value={form.target_geos}
              onChange={set('target_geos')}
            />
          </CardContent>
        </Card>

        <Card>
          <CardHeader><CardTitle>Excluded Domains</CardTitle></CardHeader>
          <CardContent>
            <ChipInput label="Domains to skip" value={form.excluded_domains} onChange={set('excluded_domains')} />
          </CardContent>
        </Card>

        <div className="flex justify-end">
          <Button variant="emerald" onClick={() => saveMutation.mutate()} disabled={saveMutation.isPending}>
            {saveMutation.isPending ? 'Saving…' : loaded ? 'Update ICP' : 'Create ICP'}
          </Button>
        </div>
      </div>
    </div>
  )
}
