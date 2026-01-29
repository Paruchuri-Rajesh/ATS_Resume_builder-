import type { Metadata } from 'next'
import { Inter } from 'next/font/google'
import './globals.css'

const inter = Inter({ subsets: ['latin'] })

export const metadata: Metadata = {
  title: 'AI Resume Generator',
  description: 'Generate ATS-optimized resumes and cover letters using AI',
}

export default function RootLayout({
  children,
}: {
  children: React.ReactNode
}) {
  return (
    <html lang="en">
      <body className={inter.className}>
        <div className="min-h-screen bg-background">
          {/* Header */}
          <header className="border-b">
            <div className="container mx-auto px-4 py-4 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <span className="text-2xl font-bold text-primary">Resume Agent</span>
                <span className="text-xs bg-primary/10 text-primary px-2 py-1 rounded-full">
                  AI-Powered
                </span>
              </div>
              <nav className="flex items-center gap-4">
                <a href="/" className="text-sm hover:text-primary transition-colors">
                  Dashboard
                </a>
                <a href="/upload" className="text-sm hover:text-primary transition-colors">
                  Upload
                </a>
                <a href="/applications" className="text-sm hover:text-primary transition-colors">
                  Applications
                </a>
              </nav>
            </div>
          </header>

          {/* Main Content */}
          <main className="container mx-auto px-4 py-8">
            {children}
          </main>

          {/* Footer */}
          <footer className="border-t mt-auto">
            <div className="container mx-auto px-4 py-4 text-center text-sm text-muted-foreground">
              <p>AI Resume Generator - Using Sonnet for quality, Haiku for efficiency</p>
            </div>
          </footer>
        </div>
      </body>
    </html>
  )
}
