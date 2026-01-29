# AI-Powered Resume & Cover Letter Generator

A full-stack multi-agent system that automatically generates personalized, ATS-optimized resumes and cover letters based on job descriptions.

## Features

- **Multi-Agent Architecture**: Specialized AI agents for each task (JD parsing, profile analysis, resume generation, etc.)
- **Smart Model Selection**: Uses Sonnet for critical tasks, Haiku for simple operations (saves ~70% on API costs)
- **GitHub Integration**: Automatically analyzes your GitHub profile to extract skills and projects
- **Notion Tracking**: Creates entries in your Notion database for application tracking
- **ATS Optimization**: Generates resumes optimized for Applicant Tracking Systems
- **Real-time Progress**: WebSocket-based progress tracking with cost monitoring
- **LaTeX Output**: Professional resume formatting with PDF generation

## Cost Optimization

| Agent | Model | Reason |
|-------|-------|--------|
| JD Fetcher | **Haiku** | Simple extraction task |
| Profile Analyzer | **Sonnet** | Needs deep code understanding |
| Resume Generator | **Sonnet** | Critical output quality |
| Cover Letter | **Haiku** | Template-based writing |
| Notion Tracker | **Haiku** | Simple CRUD operations |
| Orchestrator | **Haiku** | Coordination logic only |

**Estimated Cost Per Job**: $0.18 - $0.22

## Project Structure

```
resume-agent/
├── frontend/                 # Next.js 14 frontend
│   ├── app/                  # App router pages
│   ├── components/           # React components
│   └── lib/                  # Utilities
├── backend/
│   ├── agents/               # AI agents
│   ├── config/               # Configuration
│   ├── mcp/                  # MCP client wrappers
│   ├── services/             # Business logic
│   └── main.py               # FastAPI entry
├── data/
│   ├── generated/            # Output files
│   └── uploads/              # Input files
└── mcp_servers/              # MCP configurations
```

## Prerequisites

- Python 3.10+
- Node.js 18+
- LaTeX distribution (for PDF generation)
  - macOS: `brew install --cask mactex-no-gui`
  - Ubuntu: `sudo apt-get install texlive-latex-base texlive-latex-extra`
- Anthropic API key
- GitHub personal access token
- Notion integration API key

## Setup

### 1. Clone and Install

```bash
# Clone the repository
git clone <your-repo-url>
cd resume-agent

# Create Python virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install Python dependencies
pip install -r requirements.txt

# Install frontend dependencies
cd frontend
npm install
cd ..
```

### 2. Configure Environment

```bash
# Copy the example environment file
cp .env.example .env

# Edit .env with your API keys
```

Required environment variables:
- `ANTHROPIC_API_KEY`: Your Anthropic API key
- `GITHUB_TOKEN`: GitHub personal access token with `repo` and `read:user` scopes
- `GITHUB_USERNAME`: Your GitHub username
- `NOTION_API_KEY`: Notion integration API key
- `NOTION_DATABASE_ID`: ID of your Notion tracking database

### 3. Set Up Notion Database

Create a Notion database with these properties:
- **Company** (Title)
- **Role** (Text)
- **Status** (Select: Applied, Interviewing, Offer, Rejected)
- **Date Applied** (Date)
- **Resume** (URL)
- **Cover Letter** (URL)
- **JD Summary** (Text)
- **Notes** (Text)

### 4. Add LaTeX Template (Optional)

Place your LaTeX resume template at:
```
backend/templates/resume_template.tex
```

Or use the default template provided.

## Running the Application

### Start Backend

```bash
# Activate virtual environment
source venv/bin/activate

# Start FastAPI server
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

### Start Frontend

```bash
cd frontend
npm run dev
```

Visit `http://localhost:3000` to access the application.

## Usage

### Via Web Interface

1. Go to **Upload** page
2. Enter a job posting URL or upload an Excel file
3. Enter your GitHub username
4. Click **Start Generation**
5. Monitor progress and costs in real-time
6. Download generated files

### Excel File Format

| company_name | role | job_url | job_description |
|--------------|------|---------|-----------------|
| Google | SWE | https://... | (optional) |

### API Endpoints

```
POST /api/upload/excel     - Upload Excel file
POST /api/submit/url       - Submit single URL
GET  /api/jobs/{id}/status - Get job status
GET  /api/jobs/{id}/costs  - Get token usage
WS   /ws/progress/{id}     - Real-time progress
GET  /api/applications     - List applications
GET  /api/stats/tokens     - Usage statistics
```

## Architecture

### Agent Pipeline

```
┌─────────────┐   ┌──────────────────┐   ┌──────────────────┐
│ JD Fetcher  │──▶│ Profile Analyzer │──▶│ Resume Generator │
│   (Haiku)   │   │    (Sonnet)      │   │    (Sonnet)      │
└─────────────┘   └──────────────────┘   └──────────────────┘
                                                   │
                                                   ▼
                  ┌──────────────────┐   ┌──────────────────┐
                  │  Notion Tracker  │◀──│  Cover Letter    │
                  │     (Haiku)      │   │    (Haiku)       │
                  └──────────────────┘   └──────────────────┘
```

### Token Tracking

Every API call is logged with:
- Agent name
- Model used
- Input/output tokens
- Cost calculation

View aggregate stats at `/api/stats/tokens`.

## Development

### Adding a New Agent

1. Create agent in `backend/agents/`
2. Inherit from `BaseAgent`
3. Add to `AGENT_MODEL_CONFIG` in `backend/config/models.py`
4. Implement `get_system_prompt()` and `execute()` methods

### Model Selection

```python
# In backend/config/models.py
AGENT_MODEL_CONFIG = {
    "your_agent": ModelTier.CHEAP,  # or ModelTier.EXPENSIVE
}
```

## Troubleshooting

### LaTeX Compilation Fails
- Ensure LaTeX is installed: `which pdflatex`
- Check for special characters in generated content

### WebSocket Connection Failed
- Ensure backend is running on port 8000
- Check CORS settings in `backend/main.py`

### GitHub Rate Limiting
- Increase `GITHUB_RATE_LIMIT_DELAY` in `.env`
- Use a token with appropriate scopes

## License

MIT License

## Contributing

Contributions welcome! Please read the contributing guidelines first.
