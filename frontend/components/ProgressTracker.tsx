'use client'

import { CheckCircle, Circle, Loader2 } from 'lucide-react'

interface Step {
  id: string
  name: string
  model: 'haiku' | 'sonnet'
}

const STEPS: Step[] = [
  { id: 'fetching_jd', name: 'Scraping Job Description', model: 'haiku' },
  { id: 'analyzing_profile', name: 'Analyzing Profile & Matching Projects', model: 'haiku' },
  { id: 'generating_resume', name: 'Generating ATS Resume', model: 'sonnet' },
  { id: 'updating_notion', name: 'Updating Notion Tracker', model: 'haiku' },
]

interface ProgressTrackerProps {
  currentStep: string
  completedSteps: string[]
}

export function ProgressTracker({ currentStep, completedSteps }: ProgressTrackerProps) {
  const getStepStatus = (stepId: string) => {
    if (completedSteps.includes(stepId)) return 'completed'
    if (currentStep === stepId) return 'in_progress'
    return 'pending'
  }

  const getIcon = (status: string) => {
    switch (status) {
      case 'completed':
        return <CheckCircle className="h-5 w-5 text-green-500" />
      case 'in_progress':
        return <Loader2 className="h-5 w-5 text-blue-500 animate-spin" />
      default:
        return <Circle className="h-5 w-5 text-gray-300" />
    }
  }

  const getModelBadge = (model: 'haiku' | 'sonnet') => {
    if (model === 'sonnet') {
      return (
        <span className="px-2 py-0.5 text-xs font-medium bg-orange-100 text-orange-700 rounded">
          Sonnet
        </span>
      )
    }
    return (
      <span className="px-2 py-0.5 text-xs font-medium bg-green-100 text-green-700 rounded">
        Haiku
      </span>
    )
  }

  return (
    <div className="space-y-3">
      {STEPS.map((step) => {
        const status = getStepStatus(step.id)
        return (
          <div
            key={step.id}
            className={`flex items-center gap-3 p-3 rounded-lg transition-colors ${
              status === 'in_progress'
                ? 'bg-blue-50 border border-blue-200'
                : status === 'completed'
                ? 'bg-green-50 border border-green-200'
                : 'bg-gray-50 border border-transparent'
            }`}
          >
            {getIcon(status)}
            <span className={`flex-1 ${status === 'pending' ? 'text-gray-400' : ''}`}>
              {step.name}
            </span>
            {getModelBadge(step.model)}
          </div>
        )
      })}

      {/* Final completion state */}
      {currentStep === 'completed' && (
        <div className="flex items-center gap-3 p-3 rounded-lg bg-green-100 border border-green-300">
          <CheckCircle className="h-5 w-5 text-green-600" />
          <span className="font-medium text-green-700">All steps completed!</span>
        </div>
      )}
    </div>
  )
}
