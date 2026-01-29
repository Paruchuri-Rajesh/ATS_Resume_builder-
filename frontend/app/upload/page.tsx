'use client'

import { useState, useCallback, useRef, useEffect } from 'react'
import { Upload, Link, FileSpreadsheet, AlertCircle, CheckCircle, Loader2, Download } from 'lucide-react'
import { ProgressTracker } from '@/components/ProgressTracker'
import { CostTracker } from '@/components/CostTracker'

interface JobInput {
  company_name: string | null
  role: string | null
  job_url: string | null
  job_description: string | null
}

interface GeneratedFile {
  name: string
  path: string
  type: string
  size: number
}

interface ProcessingState {
  jobId: string | null
  jobs: JobInput[]
  isProcessing: boolean
  currentStep: string
  completedSteps: string[]
  costs: any
  error: string | null
  generatedFiles: GeneratedFile[]
  atsScore: number | null
  keywordsMatched: number | null
  resumePath: string | null
}

export default function UploadPage() {
  const [mode, setMode] = useState<'excel' | 'url'>('url')
  const [url, setUrl] = useState('')
  const [company, setCompany] = useState('')
  const [role, setRole] = useState('')
  const [dragActive, setDragActive] = useState(false)
  const [downloaded, setDownloaded] = useState(false)

  const [state, setState] = useState<ProcessingState>({
    jobId: null,
    jobs: [],
    isProcessing: false,
    currentStep: '',
    completedSteps: [],
    costs: null,
    error: null,
    generatedFiles: [],
    atsScore: null,
    keywordsMatched: null,
    resumePath: null,
  })

  const fileInputRef = useRef<HTMLInputElement>(null)
  const wsRef = useRef<WebSocket | null>(null)

  // Auto-download PDF to Downloads folder
  const autoDownloadFile = async (filePath: string) => {
    try {
      const name = filePath.split('/').pop() || 'resume.pdf'
      const res = await fetch(`http://localhost:8000/api/files/download/${encodeURIComponent(name)}`)
      if (!res.ok) throw new Error('Download failed')

      const blob = await res.blob()
      const downloadUrl = window.URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = downloadUrl
      a.download = name
      document.body.appendChild(a)
      a.click()
      window.URL.revokeObjectURL(downloadUrl)
      a.remove()
      setDownloaded(true)
    } catch (err: any) {
      setState(prev => ({ ...prev, error: err.message }))
    }
  }

  // Handle file drop for Excel
  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault()
    setDragActive(false)

    const file = e.dataTransfer.files[0]
    if (file) {
      handleFileUpload(file)
    }
  }, [])

  // Handle Excel file upload
  const handleFileUpload = async (file: File) => {
    const formData = new FormData()
    formData.append('file', file)

    try {
      const res = await fetch('http://localhost:8000/api/upload/excel', {
        method: 'POST',
        body: formData,
      })

      if (!res.ok) {
        const error = await res.json()
        throw new Error(error.detail || 'Upload failed')
      }

      const data = await res.json()
      setState(prev => ({
        ...prev,
        jobId: data.job_id,
        jobs: data.jobs,
        error: null,
      }))
    } catch (err: any) {
      setState(prev => ({ ...prev, error: err.message }))
    }
  }

  // Handle URL submit and auto-start processing
  const handleUrlSubmit = async () => {
    if (!url) return

    try {
      const res = await fetch('http://localhost:8000/api/submit/url', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ url, company, role }),
      })

      if (!res.ok) {
        const error = await res.json()
        throw new Error(error.detail || 'Submission failed')
      }

      const data = await res.json()
      const jobId = data.job_id

      setState(prev => ({
        ...prev,
        jobId: jobId,
        jobs: [{ job_url: url, company_name: company || null, role: role || null, job_description: null }],
        error: null,
        isProcessing: true,
        atsScore: null,
        keywordsMatched: null,
        resumePath: null,
      }))
      setDownloaded(false)

      // Auto-start processing with WebSocket
      startWebSocket(jobId)
    } catch (err: any) {
      setState(prev => ({ ...prev, error: err.message }))
    }
  }

  // Start WebSocket connection
  const startWebSocket = (jobId: string) => {
    const ws = new WebSocket(`ws://localhost:8000/ws/progress/${jobId}`)
    wsRef.current = ws

    ws.onmessage = (event) => {
      const message = JSON.parse(event.data)

      if (message.type === 'progress') {
        const { step, status, data } = message.data

        setState(prev => ({
          ...prev,
          currentStep: step,
          completedSteps: status === 'completed'
            ? Array.from(new Set([...prev.completedSteps, step]))
            : prev.completedSteps,
        }))

        // Capture ATS score and resume path when resume generation completes
        if (step === 'generating_resume' && status === 'completed' && data) {
          const resumePath = data.pdf_path || data.path
          setState(prev => ({
            ...prev,
            atsScore: data.ats_score != null ? data.ats_score : prev.atsScore,
            keywordsMatched: data.keywords_matched != null ? data.keywords_matched : prev.keywordsMatched,
            resumePath: resumePath || prev.resumePath,
          }))
        }
      } else if (message.type === 'cost_update') {
        setState(prev => ({ ...prev, costs: message.data }))
      } else if (message.type === 'complete') {
        setState(prev => ({
          ...prev,
          isProcessing: false,
          currentStep: 'completed',
        }))

        // Auto-download the resume PDF
        setState(prev => {
          if (prev.resumePath) {
            autoDownloadFile(prev.resumePath)
          }
          return prev
        })
      } else if (message.type === 'error' || message.type === 'job_error') {
        setState(prev => ({
          ...prev,
          isProcessing: false,
          error: message.message || message.error,
        }))
      }
    }

    ws.onerror = () => {
      setState(prev => ({
        ...prev,
        isProcessing: false,
        error: 'WebSocket connection failed',
      }))
    }

    ws.onclose = () => {
      wsRef.current = null
    }
  }

  // Start processing for Excel uploads
  const startProcessing = () => {
    if (!state.jobId) return
    setState(prev => ({ ...prev, isProcessing: true, error: null }))
    setDownloaded(false)
    startWebSocket(state.jobId)
  }

  // Cleanup WebSocket on unmount
  useEffect(() => {
    return () => {
      if (wsRef.current) {
        wsRef.current.close()
      }
    }
  }, [])

  // Manual re-download
  const handleRedownload = () => {
    if (state.resumePath) {
      autoDownloadFile(state.resumePath)
    }
  }

  // Get ATS score color
  const getAtsColor = (score: number) => {
    const pct = score * 100
    if (pct >= 90) return 'text-green-600'
    if (pct >= 75) return 'text-yellow-600'
    return 'text-red-600'
  }


  return (
    <div className="max-w-4xl mx-auto space-y-8">
      <div>
        <h1 className="text-3xl font-bold">Generate ATS Resume</h1>
        <p className="text-muted-foreground mt-2">
          Add job descriptions to generate 1-page ATS-optimized resumes with your top 3 matching projects.
        </p>
      </div>

      {/* Mode Selection */}
      <div className="flex gap-2 border-b">
        <button
          onClick={() => setMode('url')}
          className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors ${
            mode === 'url'
              ? 'border-primary text-primary'
              : 'border-transparent text-muted-foreground hover:text-foreground'
          }`}
        >
          <Link className="h-4 w-4 inline mr-2" />
          Single URL
        </button>
        <button
          onClick={() => setMode('excel')}
          className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors ${
            mode === 'excel'
              ? 'border-primary text-primary'
              : 'border-transparent text-muted-foreground hover:text-foreground'
          }`}
        >
          <FileSpreadsheet className="h-4 w-4 inline mr-2" />
          Excel Upload
        </button>
      </div>

      {/* Error Display */}
      {state.error && (
        <div className="bg-destructive/10 border border-destructive/20 rounded-lg p-4 flex items-start gap-3">
          <AlertCircle className="h-5 w-5 text-destructive shrink-0 mt-0.5" />
          <div>
            <p className="font-medium text-destructive">Error</p>
            <p className="text-sm text-destructive/80">{state.error}</p>
          </div>
        </div>
      )}

      {/* URL Input Mode */}
      {mode === 'url' && !state.isProcessing && state.currentStep !== 'completed' && (
        <div className="border rounded-lg p-6 space-y-4">
          <div>
            <label className="block text-sm font-medium mb-2">Job URL</label>
            <input
              type="url"
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              placeholder="https://careers.example.com/job/123"
              className="w-full px-4 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-primary"
            />
          </div>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium mb-2">Company (optional)</label>
              <input
                type="text"
                value={company}
                onChange={(e) => setCompany(e.target.value)}
                placeholder="Google"
                className="w-full px-4 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-primary"
              />
            </div>
            <div>
              <label className="block text-sm font-medium mb-2">Role (optional)</label>
              <input
                type="text"
                value={role}
                onChange={(e) => setRole(e.target.value)}
                placeholder="Software Engineer"
                className="w-full px-4 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-primary"
              />
            </div>
          </div>
          <button
            onClick={handleUrlSubmit}
            disabled={!url}
            className="w-full py-2 px-4 bg-primary text-primary-foreground rounded-lg font-medium hover:bg-primary/90 disabled:opacity-50 disabled:cursor-not-allowed transition-colors flex items-center justify-center gap-2"
          >
            <Zap className="h-4 w-4" />
            Generate Resume
          </button>
        </div>
      )}

      {/* Excel Upload Mode */}
      {mode === 'excel' && !state.jobId && (
        <div
          className={`border-2 border-dashed rounded-lg p-12 text-center transition-colors ${
            dragActive ? 'border-primary bg-primary/5' : 'border-muted-foreground/25'
          }`}
          onDragOver={(e) => { e.preventDefault(); setDragActive(true) }}
          onDragLeave={() => setDragActive(false)}
          onDrop={handleDrop}
        >
          <Upload className="h-12 w-12 mx-auto text-muted-foreground" />
          <h3 className="mt-4 font-semibold">Drop your Excel file here</h3>
          <p className="text-sm text-muted-foreground mt-2">
            or click to browse
          </p>
          <input
            ref={fileInputRef}
            type="file"
            accept=".xlsx,.xls,.csv"
            className="hidden"
            onChange={(e) => e.target.files?.[0] && handleFileUpload(e.target.files[0])}
          />
          <button
            onClick={() => fileInputRef.current?.click()}
            className="mt-4 px-4 py-2 border rounded-lg hover:bg-muted transition-colors"
          >
            Select File
          </button>
          <p className="text-xs text-muted-foreground mt-4">
            Expected columns: company_name, role, job_url, job_description (optional)
          </p>
        </div>
      )}

      {/* Jobs Loaded from Excel - Start Processing */}
      {mode === 'excel' && state.jobId && !state.isProcessing && state.currentStep !== 'completed' && (
        <div className="border rounded-lg p-6 space-y-4">
          <div className="flex items-center gap-2 text-green-600">
            <CheckCircle className="h-5 w-5" />
            <span className="font-medium">
              {state.jobs.length} job{state.jobs.length > 1 ? 's' : ''} loaded
            </span>
          </div>

          {/* Job Preview */}
          <div className="space-y-2">
            <h4 className="font-medium text-sm">Jobs to Process:</h4>
            <div className="max-h-40 overflow-y-auto space-y-2">
              {state.jobs.map((job, i) => (
                <div key={i} className="p-3 bg-muted/50 rounded-lg text-sm">
                  <span className="font-medium">{job.company_name || 'Unknown'}</span>
                  {job.role && <span className="text-muted-foreground"> - {job.role}</span>}
                </div>
              ))}
            </div>
          </div>

          <button
            onClick={startProcessing}
            className="w-full py-2 px-4 bg-primary text-primary-foreground rounded-lg font-medium hover:bg-primary/90 transition-colors flex items-center justify-center gap-2"
          >
            <Zap className="h-4 w-4" />
            Start Generation
          </button>
        </div>
      )}

      {/* Processing Progress */}
      {(state.isProcessing || state.currentStep === 'completed') && (
        <div className="grid md:grid-cols-2 gap-6">
          <div className="border rounded-lg p-6">
            <h3 className="font-semibold mb-4">Progress</h3>
            <ProgressTracker
              currentStep={state.currentStep}
              completedSteps={state.completedSteps}
            />
          </div>

          <div className="border rounded-lg p-6">
            <h3 className="font-semibold mb-4">Token Usage</h3>
            {state.costs ? (
              <CostTracker costs={state.costs} />
            ) : (
              <div className="flex items-center justify-center h-32 text-muted-foreground">
                <Loader2 className="h-6 w-6 animate-spin mr-2" />
                Waiting for data...
              </div>
            )}
          </div>
        </div>
      )}

      {/* Completion - Auto-downloaded + ATS Score */}
      {state.currentStep === 'completed' && (
        <div className="border border-green-200 bg-green-50 rounded-lg p-6">
          <div className="text-center mb-6">
            <CheckCircle className="h-12 w-12 mx-auto text-green-600" />
            <h3 className="mt-4 font-semibold text-green-800">Resume Generated & Downloaded!</h3>
            <p className="text-sm text-green-600 mt-2">
              {downloaded
                ? 'Your ATS-optimized resume has been saved to your Downloads folder.'
                : 'Your ATS-optimized resume is ready.'}
            </p>
          </div>

          {/* ATS Score Display */}
          {state.atsScore != null && (
            <div className="mb-6 p-4 bg-white rounded-lg border">
              <h4 className="font-semibold text-sm mb-3 text-center">ATS Compatibility Score</h4>
              <div className="flex items-center justify-center gap-4">
                <div className="relative w-24 h-24">
                  <svg className="w-24 h-24 transform -rotate-90" viewBox="0 0 100 100">
                    <circle cx="50" cy="50" r="42" fill="none" stroke="#e5e7eb" strokeWidth="8" />
                    <circle
                      cx="50" cy="50" r="42" fill="none"
                      stroke={state.atsScore >= 0.9 ? '#22c55e' : state.atsScore >= 0.75 ? '#eab308' : '#ef4444'}
                      strokeWidth="8"
                      strokeDasharray={`${state.atsScore * 264} 264`}
                      strokeLinecap="round"
                    />
                  </svg>
                  <div className="absolute inset-0 flex items-center justify-center">
                    <span className={`text-2xl font-bold ${getAtsColor(state.atsScore)}`}>
                      {Math.round(state.atsScore * 100)}%
                    </span>
                  </div>
                </div>
                <div className="text-sm space-y-1">
                  {state.keywordsMatched != null && (
                    <p className="text-muted-foreground">
                      <span className="font-medium text-foreground">{state.keywordsMatched}</span> keywords matched
                    </p>
                  )}
                  <p className={`font-medium ${getAtsColor(state.atsScore)}`}>
                    {state.atsScore >= 0.9 ? 'Excellent' : state.atsScore >= 0.75 ? 'Good' : 'Needs Improvement'}
                  </p>
                </div>
              </div>
            </div>
          )}

          {/* Re-download & Generate Another */}
          <div className="flex gap-4 justify-center">
            {state.resumePath && (
              <button
                onClick={handleRedownload}
                className="px-4 py-2 border border-green-600 text-green-700 rounded-lg hover:bg-green-100 transition-colors flex items-center gap-2"
              >
                <Download className="h-4 w-4" />
                Download Again
              </button>
            )}
            <button
              onClick={() => {
                setState({
                  jobId: null,
                  jobs: [],
                  isProcessing: false,
                  currentStep: '',
                  completedSteps: [],
                  costs: null,
                  error: null,
                  generatedFiles: [],
                  atsScore: null,
                  keywordsMatched: null,
                  resumePath: null,
                })
                setUrl('')
                setCompany('')
                setRole('')
                setDownloaded(false)
              }}
              className="px-4 py-2 bg-green-600 text-white rounded-lg hover:bg-green-700 transition-colors"
            >
              Generate Another
            </button>
          </div>
        </div>
      )}
    </div>
  )
}

function Zap({ className }: { className?: string }) {
  return (
    <svg className={className} fill="none" stroke="currentColor" viewBox="0 0 24 24">
      <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2" />
    </svg>
  )
}
