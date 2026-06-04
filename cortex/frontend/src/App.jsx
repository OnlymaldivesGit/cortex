import { BrowserRouter, Routes, Route } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { ToastProvider } from '@/components/ui/toast'
import Layout from '@/components/Layout'
import Dashboard from '@/pages/Dashboard'
import Triggers from '@/pages/Triggers'
import Drafts from '@/pages/Drafts'
import ICPConfig from '@/pages/ICPConfig'
import Pipeline from '@/pages/Pipeline'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: { staleTime: 30000, retry: 1 },
  },
})

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
        <BrowserRouter>
          <Layout>
            <Routes>
              <Route path="/" element={<Dashboard />} />
              <Route path="/triggers" element={<Triggers />} />
              <Route path="/drafts" element={<Drafts />} />
              <Route path="/icp" element={<ICPConfig />} />
              <Route path="/pipeline" element={<Pipeline />} />
            </Routes>
          </Layout>
        </BrowserRouter>
      </ToastProvider>
    </QueryClientProvider>
  )
}
