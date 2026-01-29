'use client'

import { useState, useEffect } from 'react'
import { FileText, Upload, History, DollarSign, Zap, Brain } from 'lucide-react'
import Link from 'next/link'

interface Stats {
  total_sessions: number
  total_cost: string
  total_tokens: number
  average_cost_per_job: string
}

interface ModelConfig {
  configuration: Record<string, { model: string; tier: string }>
  cost_estimate: {
    total_estimated_cost: string
    cost_range: string
  }
}

export default function Dashboard() {
  const [stats, setStats] = useState<Stats | null>(null)
  const [modelConfig, setModelConfig] = useState<ModelConfig | null>(null)
  const [healthStatus, setHealthStatus] = useState<any>(null)

  useEffect(() => {
    // Fetch stats
    fetch('/api/stats/tokens')
      .then(res => res.json())
      .then(setStats)
      .catch(console.error)

    // Fetch model config
    fetch('/api/info/models')
      .then(res => res.json())
      .then(setModelConfig)
      .catch(console.error)

    // Fetch health status
    fetch('/api/health')
      .then(res => res.json())
      .then(setHealthStatus)
      .catch(console.error)
  }, [])

  return (
    <div className="space-y-8">
      {/* Hero Section */}
      <div className="text-center space-y-4">
        <h1 className="text-4xl font-bold">AI-Powered Resume Generator</h1>
        <p className="text-lg text-muted-foreground max-w-2xl mx-auto">
          Generate ATS-optimized resumes and cover letters tailored to job descriptions.
          Powered by multi-agent AI with smart model selection for cost efficiency.
        </p>
      </div>

      {/* Quick Actions */}
      <div className="grid md:grid-cols-3 gap-4">
        <Link href="/upload" className="block">
          <div className="border rounded-lg p-6 hover:border-primary hover:bg-primary/5 transition-all cursor-pointer">
            <div className="flex items-center gap-4">
              <div className="p-3 bg-primary/10 rounded-lg">
                <Upload className="h-6 w-6 text-primary" />
              </div>
              <div>
                <h3 className="font-semibold">Upload Jobs</h3>
                <p className="text-sm text-muted-foreground">Upload Excel or enter URL</p>
              </div>
            </div>
          </div>
        </Link>

        <Link href="/applications" className="block">
          <div className="border rounded-lg p-6 hover:border-primary hover:bg-primary/5 transition-all cursor-pointer">
            <div className="flex items-center gap-4">
              <div className="p-3 bg-green-100 rounded-lg">
                <History className="h-6 w-6 text-green-600" />
              </div>
              <div>
                <h3 className="font-semibold">Applications</h3>
                <p className="text-sm text-muted-foreground">View tracked applications</p>
              </div>
            </div>
          </div>
        </Link>

        <div className="border rounded-lg p-6 hover:border-primary hover:bg-primary/5 transition-all cursor-pointer">
          <div className="flex items-center gap-4">
            <div className="p-3 bg-purple-100 rounded-lg">
              <FileText className="h-6 w-6 text-purple-600" />
            </div>
            <div>
              <h3 className="font-semibold">Generated Files</h3>
              <p className="text-sm text-muted-foreground">Download resumes & cover letters</p>
            </div>
          </div>
        </div>
      </div>

      {/* Stats Cards */}
      <div className="grid md:grid-cols-4 gap-4">
        <div className="border rounded-lg p-4">
          <div className="flex items-center justify-between">
            <span className="text-sm text-muted-foreground">Total Jobs Processed</span>
            <History className="h-4 w-4 text-muted-foreground" />
          </div>
          <p className="text-2xl font-bold mt-2">
            {stats?.total_sessions || 0}
          </p>
        </div>

        <div className="border rounded-lg p-4">
          <div className="flex items-center justify-between">
            <span className="text-sm text-muted-foreground">Total Tokens Used</span>
            <Zap className="h-4 w-4 text-muted-foreground" />
          </div>
          <p className="text-2xl font-bold mt-2">
            {stats?.total_tokens?.toLocaleString() || 0}
          </p>
        </div>

        <div className="border rounded-lg p-4">
          <div className="flex items-center justify-between">
            <span className="text-sm text-muted-foreground">Total Cost</span>
            <DollarSign className="h-4 w-4 text-muted-foreground" />
          </div>
          <p className="text-2xl font-bold mt-2 text-green-600">
            {stats?.total_cost || '$0.00'}
          </p>
        </div>

        <div className="border rounded-lg p-4">
          <div className="flex items-center justify-between">
            <span className="text-sm text-muted-foreground">Avg Cost/Job</span>
            <DollarSign className="h-4 w-4 text-muted-foreground" />
          </div>
          <p className="text-2xl font-bold mt-2">
            {stats?.average_cost_per_job || '$0.00'}
          </p>
        </div>
      </div>

      {/* Model Configuration */}
      <div className="border rounded-lg p-6">
        <h2 className="text-xl font-semibold mb-4 flex items-center gap-2">
          <Brain className="h-5 w-5" />
          Agent Model Configuration
        </h2>
        <p className="text-sm text-muted-foreground mb-4">
          Smart model selection for cost optimization: Sonnet for critical tasks, Haiku for simple operations.
        </p>

        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-4">
          {modelConfig?.configuration && Object.entries(modelConfig.configuration).map(([agent, config]) => (
            <div key={agent} className="flex items-center justify-between p-3 bg-muted/50 rounded-lg">
              <span className="capitalize">{agent.replace('_', ' ')}</span>
              <span className={`px-2 py-1 rounded text-xs font-medium ${
                config.tier === 'expensive'
                  ? 'bg-orange-100 text-orange-700'
                  : 'bg-green-100 text-green-700'
              }`}>
                {config.tier === 'expensive' ? 'Sonnet' : 'Haiku'}
              </span>
            </div>
          ))}
        </div>

        {modelConfig?.cost_estimate && (
          <div className="mt-4 p-4 bg-blue-50 rounded-lg">
            <p className="text-sm">
              <strong>Estimated Cost Per Job:</strong> {modelConfig.cost_estimate.total_estimated_cost}
              <span className="text-muted-foreground ml-2">
                (Range: {modelConfig.cost_estimate.cost_range})
              </span>
            </p>
          </div>
        )}
      </div>

      {/* System Status */}
      <div className="border rounded-lg p-6">
        <h2 className="text-xl font-semibold mb-4">System Status</h2>
        <div className="grid md:grid-cols-4 gap-4">
          <div className="flex items-center gap-2">
            <div className={`w-2 h-2 rounded-full ${healthStatus?.services?.anthropic ? 'bg-green-500' : 'bg-red-500'}`} />
            <span className="text-sm">Anthropic API</span>
          </div>
          <div className="flex items-center gap-2">
            <div className={`w-2 h-2 rounded-full ${healthStatus?.services?.github ? 'bg-green-500' : 'bg-yellow-500'}`} />
            <span className="text-sm">GitHub MCP</span>
          </div>
          <div className="flex items-center gap-2">
            <div className={`w-2 h-2 rounded-full ${healthStatus?.services?.notion ? 'bg-green-500' : 'bg-yellow-500'}`} />
            <span className="text-sm">Notion MCP</span>
          </div>
          <div className="flex items-center gap-2">
            <div className={`w-2 h-2 rounded-full ${healthStatus?.services?.latex?.available ? 'bg-green-500' : 'bg-yellow-500'}`} />
            <span className="text-sm">LaTeX ({healthStatus?.services?.latex?.backend || 'N/A'})</span>
          </div>
        </div>
      </div>
    </div>
  )
}
