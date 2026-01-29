'use client'

import { useState, useEffect } from 'react'
import { FileText, ExternalLink, Download, Search, Filter } from 'lucide-react'
import { CostDisplay } from '@/components/CostTracker'

interface Application {
  id: string
  company: string
  role: string
  generated_at: string
  resume_path: string | null
  cover_letter_path: string | null
  notion_url: string | null
  status: string
  token_usage: {
    total_tokens: number
    total_cost: string
    breakdown: Record<string, any>
  } | null
}

export default function ApplicationsPage() {
  const [applications, setApplications] = useState<Application[]>([])
  const [loading, setLoading] = useState(true)
  const [searchTerm, setSearchTerm] = useState('')
  const [statusFilter, setStatusFilter] = useState<string | null>(null)

  useEffect(() => {
    fetchApplications()
  }, [statusFilter])

  const fetchApplications = async () => {
    setLoading(true)
    try {
      const params = new URLSearchParams()
      if (statusFilter) params.append('status', statusFilter)

      const res = await fetch(`/api/applications?${params}`)
      const data = await res.json()
      setApplications(data.applications || [])
    } catch (error) {
      console.error('Failed to fetch applications:', error)
    } finally {
      setLoading(false)
    }
  }

  const filteredApplications = applications.filter(app =>
    app.company.toLowerCase().includes(searchTerm.toLowerCase()) ||
    app.role.toLowerCase().includes(searchTerm.toLowerCase())
  )

  const formatDate = (dateStr: string) => {
    return new Date(dateStr).toLocaleDateString('en-US', {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    })
  }

  const getStatusBadge = (status: string) => {
    const colors: Record<string, string> = {
      completed: 'bg-green-100 text-green-700',
      failed: 'bg-red-100 text-red-700',
      processing: 'bg-blue-100 text-blue-700',
      pending: 'bg-gray-100 text-gray-700',
    }
    return (
      <span className={`px-2 py-0.5 text-xs font-medium rounded ${colors[status] || colors.pending}`}>
        {status}
      </span>
    )
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold">Applications</h1>
          <p className="text-muted-foreground mt-1">
            Track all your generated resumes and cover letters
          </p>
        </div>
        <div className="text-sm text-muted-foreground">
          {filteredApplications.length} applications
        </div>
      </div>

      {/* Filters */}
      <div className="flex gap-4">
        <div className="flex-1 relative">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
          <input
            type="text"
            placeholder="Search by company or role..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="w-full pl-10 pr-4 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-primary"
          />
        </div>
        <div className="flex items-center gap-2">
          <Filter className="h-4 w-4 text-muted-foreground" />
          <select
            value={statusFilter || ''}
            onChange={(e) => setStatusFilter(e.target.value || null)}
            className="border rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-primary"
          >
            <option value="">All Status</option>
            <option value="completed">Completed</option>
            <option value="failed">Failed</option>
            <option value="processing">Processing</option>
          </select>
        </div>
      </div>

      {/* Applications List */}
      {loading ? (
        <div className="text-center py-12 text-muted-foreground">
          Loading applications...
        </div>
      ) : filteredApplications.length === 0 ? (
        <div className="text-center py-12 border rounded-lg">
          <FileText className="h-12 w-12 mx-auto text-muted-foreground" />
          <h3 className="mt-4 font-semibold">No applications yet</h3>
          <p className="text-sm text-muted-foreground mt-2">
            Generate your first resume to see it here
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {filteredApplications.map((app) => (
            <div key={app.id} className="border rounded-lg p-4 hover:border-primary/50 transition-colors">
              <div className="flex items-start justify-between">
                <div className="flex-1">
                  <div className="flex items-center gap-3">
                    <h3 className="font-semibold">{app.company}</h3>
                    {getStatusBadge(app.status)}
                  </div>
                  <p className="text-muted-foreground">{app.role}</p>
                  <p className="text-sm text-muted-foreground mt-1">
                    Generated: {formatDate(app.generated_at)}
                  </p>
                </div>

                {/* Token Usage */}
                {app.token_usage && (
                  <CostDisplay
                    cost={app.token_usage.total_cost}
                    tokens={app.token_usage.total_tokens}
                  />
                )}
              </div>

              {/* Actions */}
              <div className="flex gap-2 mt-4">
                {app.resume_path && (
                  <a
                    href={`/api/files/download/${app.resume_path.split('/').pop()}`}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 text-sm border rounded-lg hover:bg-muted transition-colors"
                  >
                    <Download className="h-4 w-4" />
                    Resume
                  </a>
                )}
                {app.cover_letter_path && (
                  <a
                    href={`/api/files/download/${app.cover_letter_path.split('/').pop()}`}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 text-sm border rounded-lg hover:bg-muted transition-colors"
                  >
                    <Download className="h-4 w-4" />
                    Cover Letter
                  </a>
                )}
                {app.notion_url && (
                  <a
                    href={app.notion_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 text-sm border rounded-lg hover:bg-muted transition-colors"
                  >
                    <ExternalLink className="h-4 w-4" />
                    Notion
                  </a>
                )}
              </div>

              {/* Token Breakdown (expandable) */}
              {app.token_usage?.breakdown && (
                <details className="mt-4">
                  <summary className="text-sm text-muted-foreground cursor-pointer hover:text-foreground">
                    Token breakdown
                  </summary>
                  <div className="mt-2 grid grid-cols-2 md:grid-cols-3 gap-2 text-sm">
                    {Object.entries(app.token_usage.breakdown).map(([agent, data]) => (
                      <div key={agent} className="p-2 bg-muted/50 rounded">
                        <div className="font-medium capitalize">{agent.replace('_', ' ')}</div>
                        <div className="text-muted-foreground">
                          {(data as any).total_tokens || 0} tokens
                        </div>
                      </div>
                    ))}
                  </div>
                </details>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
