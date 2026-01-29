'use client'

interface AgentCost {
  model: string
  model_tier: string
  calls: number
  input_tokens: number
  output_tokens: number
  total_tokens: number
  cost: number
}

interface CostSummary {
  session_id: string
  job_id?: string
  company?: string
  role?: string
  total_tokens: number
  total_input_tokens: number
  total_output_tokens: number
  total_cost: string
  total_cost_raw: number
  breakdown: Record<string, AgentCost>
}

interface CostTrackerProps {
  costs: CostSummary
}

export function CostTracker({ costs }: CostTrackerProps) {
  const getModelBadge = (tier: string) => {
    if (tier === 'sonnet') {
      return (
        <span className="px-1.5 py-0.5 text-xs font-medium bg-orange-100 text-orange-700 rounded">
          Sonnet
        </span>
      )
    }
    return (
      <span className="px-1.5 py-0.5 text-xs font-medium bg-green-100 text-green-700 rounded">
        Haiku
      </span>
    )
  }

  const formatCost = (cost: number) => {
    return `$${cost.toFixed(4)}`
  }

  const sortedAgents = Object.entries(costs.breakdown || {}).sort((a, b) => {
    // Sort by cost descending
    return b[1].cost - a[1].cost
  })

  return (
    <div className="space-y-4">
      {/* Agent Breakdown */}
      <div className="space-y-2">
        {sortedAgents.map(([agent, data]) => (
          <div
            key={agent}
            className="flex items-center justify-between p-2 bg-gray-50 rounded-lg"
          >
            <div className="flex items-center gap-2">
              <span className="font-medium capitalize text-sm">
                {agent.replace('_', ' ')}
              </span>
              {getModelBadge(data.model_tier)}
            </div>
            <div className="text-right text-sm">
              <div className="font-mono">{data.total_tokens.toLocaleString()} tokens</div>
              <div className="text-muted-foreground">{formatCost(data.cost)}</div>
            </div>
          </div>
        ))}
      </div>

      {/* Summary */}
      <div className="border-t pt-4">
        <div className="flex justify-between items-center">
          <div>
            <span className="font-semibold">Total</span>
            <div className="text-sm text-muted-foreground">
              {costs.total_input_tokens.toLocaleString()} in / {costs.total_output_tokens.toLocaleString()} out
            </div>
          </div>
          <div className="text-right">
            <div className="font-mono font-bold text-lg">
              {costs.total_tokens.toLocaleString()} tokens
            </div>
            <div className="text-green-600 font-semibold">{costs.total_cost}</div>
          </div>
        </div>
      </div>

      {/* Model Cost Comparison */}
      <div className="bg-blue-50 rounded-lg p-3 text-sm">
        <div className="flex items-center gap-2 mb-2">
          <span className="font-medium text-blue-700">Cost Optimization</span>
        </div>
        <p className="text-blue-600 text-xs">
          Using Sonnet for critical tasks (profile analysis, resume generation) and
          Haiku for simple operations saves approximately 70% compared to using Sonnet for everything.
        </p>
      </div>
    </div>
  )
}

// Standalone component for displaying historical costs
export function CostDisplay({ cost, tokens }: { cost: string; tokens: number }) {
  return (
    <div className="inline-flex items-center gap-2 px-2 py-1 bg-gray-100 rounded text-sm">
      <span className="font-mono">{tokens.toLocaleString()}</span>
      <span className="text-muted-foreground">tokens</span>
      <span className="text-green-600 font-medium">{cost}</span>
    </div>
  )
}
