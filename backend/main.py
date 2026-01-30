"""
FastAPI Main Entry Point

AI-Powered Resume & Cover Letter Generation System
Provides REST API and WebSocket endpoints for the multi-agent system.
"""

import logging
import os
import uuid
from pathlib import Path
from typing import Dict, Any, List, Optional
from contextlib import asynccontextmanager

from fastapi import FastAPI, UploadFile, File, WebSocket, WebSocketDisconnect, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from anthropic import AsyncAnthropic

from backend.config.settings import Settings
from backend.config.models import estimate_job_cost
from backend.agents.orchestrator import OrchestratorAgent
from backend.services.token_tracker import TokenTracker, create_tracker
from backend.services.excel_parser import ExcelParser
from backend.services.url_scraper import URLScraper
from backend.services.latex_generator import LaTeXGenerator
from backend.services.pdf_converter import PDFConverter
from backend.services.pdf_parser import PDFParser
from backend.mcp.github_client import GitHubMCPClient
from backend.mcp.notion_client import NotionMCPClient
from backend.mcp.filesystem_client import FilesystemClient
from backend.models.schemas import (
    JobInput,
    ExcelUploadResponse,
    URLSubmitRequest,
    URLSubmitResponse,
    JobResult,
    JobStatus,
    CostEstimateSummary
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Load settings
try:
    settings = Settings()
except Exception as e:
    logger.warning(f"Could not load settings: {e}. Using defaults.")
    settings = None

# Store active jobs and connections
active_jobs: Dict[str, Dict[str, Any]] = {}
active_connections: Dict[str, WebSocket] = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    logger.info("Starting Resume Agent API...")

    # Initialize services
    app.state.excel_parser = ExcelParser()
    app.state.url_scraper = URLScraper(
        api_key=settings.RTRVR_API_KEY if settings else None
    )
    app.state.latex_generator = LaTeXGenerator(
        template_path="backend/templates/resume_template.tex"
    )
    app.state.pdf_converter = PDFConverter()
    app.state.pdf_parser = PDFParser()
    app.state.filesystem = FilesystemClient()

    # Path for reference resume PDF - auto-load on startup
    app.state.master_resume_path = Path("data/uploads/ASML_s_Resume.pdf")
    app.state.master_resume_content = None

    # Auto-load reference resume PDF if it exists
    if app.state.master_resume_path.exists():
        try:
            content = app.state.master_resume_path.read_bytes()
            app.state.master_resume_content = app.state.pdf_parser.parse_resume_from_bytes(content)
            logger.info(f"Auto-loaded ASML_s_Resume.pdf with {len(app.state.master_resume_content.get('projects', []))} projects")
        except Exception as e:
            logger.warning(f"Failed to auto-load ASML_s_Resume.pdf: {e}")

    # Initialize API clients if settings available
    if settings:
        app.state.anthropic_client = AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)
        app.state.google_api_key = settings.GOOGLE_API_KEY
        app.state.groq_api_key = settings.GROQ_API_KEY  # Groq for fast & free inference
        app.state.github_mcp = GitHubMCPClient(settings.GITHUB_TOKEN)
        app.state.notion_mcp = NotionMCPClient(
            settings.NOTION_API_KEY,
            settings.NOTION_DATABASE_ID
        )
    else:
        app.state.anthropic_client = None
        app.state.google_api_key = None
        app.state.groq_api_key = None
        app.state.github_mcp = None
        app.state.notion_mcp = None

    yield

    # Cleanup
    logger.info("Shutting down Resume Agent API...")


# Create FastAPI app
app = FastAPI(
    title="AI Resume Generator API",
    description="Multi-agent system for ATS-optimized resume and cover letter generation",
    version="1.0.0",
    lifespan=lifespan
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============== Health & Info Endpoints ==============

@app.get("/")
async def root():
    """API root endpoint."""
    return {
        "name": "AI Resume Generator API",
        "version": "1.0.0",
        "status": "running"
    }


@app.get("/api/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "services": {
            "anthropic": app.state.anthropic_client is not None,
            "github": app.state.github_mcp is not None,
            "notion": app.state.notion_mcp is not None,
            "latex": app.state.pdf_converter.check_latex_installation()
        }
    }


@app.get("/api/info/models")
async def get_model_info():
    """Get model configuration info."""
    from backend.config.models import AGENT_MODEL_CONFIG, MODELS, get_model_config

    return {
        "configuration": {
            agent: {
                "model": get_model_config(agent).model_id,
                "display_name": get_model_config(agent).display_name,
                "provider": get_model_config(agent).provider.value
            }
            for agent in AGENT_MODEL_CONFIG.keys()
            if "_" in agent  # Only show snake_case keys
        },
        "cost_estimate": estimate_job_cost()
    }


# ============== File Upload Endpoints ==============

@app.post("/api/upload/excel", response_model=ExcelUploadResponse)
async def upload_excel(file: UploadFile = File(...)):
    """
    Upload an Excel file with job listings.

    Expected columns: company_name, role, job_url, job_description (optional)
    """
    logger.info(f"Receiving Excel upload: {file.filename}")

    # Read file content
    content = await file.read()

    # Parse Excel
    try:
        jobs = app.state.excel_parser.parse(content, file.filename)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to parse file: {e}")

    if not jobs:
        raise HTTPException(status_code=400, detail="No valid jobs found in file")

    # Create job batch
    job_id = str(uuid.uuid4())
    active_jobs[job_id] = {
        "jobs": jobs,
        "status": "pending",
        "current_index": 0,
        "results": []
    }

    # Save uploaded file
    app.state.filesystem.save_upload(content, file.filename)

    return ExcelUploadResponse(
        job_id=job_id,
        job_count=len(jobs),
        jobs=jobs
    )


@app.post("/api/upload/master-pdf")
async def upload_master_pdf(file: UploadFile = File(...)):
    """
    Upload the master resume/portfolio PDF containing all projects and experience.

    This PDF will be parsed to extract projects, skills, and experience
    for generating ATS-optimized resumes.
    """
    logger.info(f"Receiving master PDF upload: {file.filename}")

    if not file.filename.lower().endswith('.pdf'):
        raise HTTPException(status_code=400, detail="File must be a PDF")

    content = await file.read()

    # Parse the PDF
    try:
        parsed_content = app.state.pdf_parser.parse_resume_from_bytes(content)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to parse PDF: {e}")

    # Save the PDF
    app.state.master_resume_path.parent.mkdir(parents=True, exist_ok=True)
    app.state.master_resume_path.write_bytes(content)

    # Store parsed content for processing
    app.state.master_resume_content = parsed_content

    return {
        "status": "success",
        "message": "Master PDF uploaded and parsed successfully",
        "projects_found": len(parsed_content.get("projects", [])),
        "experience_found": len(parsed_content.get("experience", [])),
        "skills": parsed_content.get("skills", {}),
        "contact_info": parsed_content.get("contact_info", {})
    }


@app.get("/api/upload/master-pdf/status")
async def get_master_pdf_status():
    """Check if a master PDF is uploaded and get its parsed content."""
    if app.state.master_resume_content:
        return {
            "uploaded": True,
            "projects_count": len(app.state.master_resume_content.get("projects", [])),
            "experience_count": len(app.state.master_resume_content.get("experience", [])),
            "skills": app.state.master_resume_content.get("skills", {})
        }
    elif app.state.master_resume_path.exists():
        # Parse it if file exists but not loaded
        content = app.state.master_resume_path.read_bytes()
        app.state.master_resume_content = app.state.pdf_parser.parse_resume_from_bytes(content)
        return {
            "uploaded": True,
            "projects_count": len(app.state.master_resume_content.get("projects", [])),
            "experience_count": len(app.state.master_resume_content.get("experience", [])),
            "skills": app.state.master_resume_content.get("skills", {})
        }
    return {"uploaded": False}


@app.post("/api/submit/url", response_model=URLSubmitResponse)
async def submit_url(request: URLSubmitRequest):
    """Submit a single job URL for processing."""
    logger.info(f"Received URL submission: {request.url}")

    job_id = str(uuid.uuid4())
    active_jobs[job_id] = {
        "jobs": [JobInput(
            job_url=request.url,
            company_name=request.company,
            role=request.role
        )],
        "status": "pending",
        "current_index": 0,
        "results": []
    }

    return URLSubmitResponse(job_id=job_id)


# ============== Processing Endpoints ==============

@app.get("/api/jobs/{job_id}/status")
async def get_job_status(job_id: str):
    """Get the status of a job batch."""
    if job_id not in active_jobs:
        raise HTTPException(status_code=404, detail="Job not found")

    job_data = active_jobs[job_id]

    return {
        "job_id": job_id,
        "status": job_data["status"],
        "total_jobs": len(job_data["jobs"]),
        "current_index": job_data["current_index"],
        "results": job_data["results"]
    }


@app.get("/api/jobs/{job_id}/costs")
async def get_job_costs(job_id: str):
    """Get token usage and costs for a job."""
    if job_id not in active_jobs:
        raise HTTPException(status_code=404, detail="Job not found")

    job_data = active_jobs[job_id]

    # Aggregate costs from results
    total_cost = 0.0
    total_tokens = 0

    for result in job_data.get("results", []):
        if "costs" in result:
            total_cost += result["costs"].get("total_cost_raw", 0)
            total_tokens += result["costs"].get("total_tokens", 0)

    return {
        "job_id": job_id,
        "total_cost": f"${total_cost:.4f}",
        "total_tokens": total_tokens,
        "results_count": len(job_data["results"])
    }


# ============== WebSocket Endpoints ==============

@app.websocket("/ws/progress/{job_id}")
async def websocket_progress(websocket: WebSocket, job_id: str):
    """
    WebSocket endpoint for real-time progress updates.

    Streams processing progress and cost updates during resume generation.
    """
    await websocket.accept()
    active_connections[job_id] = websocket

    if job_id not in active_jobs:
        await websocket.send_json({"type": "error", "message": "Job not found"})
        await websocket.close(code=4004)
        return

    if not app.state.anthropic_client:
        await websocket.send_json({
            "type": "error",
            "message": "API not configured. Set ANTHROPIC_API_KEY in environment."
        })
        await websocket.close(code=4001)
        return

    job_data = active_jobs[job_id]
    job_data["status"] = "processing"

    # Check if master PDF is loaded
    if not app.state.master_resume_content:
        # Try to load from file if exists
        if app.state.master_resume_path.exists():
            content = app.state.master_resume_path.read_bytes()
            app.state.master_resume_content = app.state.pdf_parser.parse_resume_from_bytes(content)
        else:
            await websocket.send_json({
                "type": "error",
                "message": "No master PDF uploaded. Please upload your resume/portfolio PDF first."
            })
            await websocket.close(code=4002)
            return

    try:
        # Create token tracker for this job
        token_tracker = create_tracker()

        # Create orchestrator with PDF content and Notion integration
        orchestrator = OrchestratorAgent(
            client=app.state.anthropic_client,
            token_tracker=token_tracker,
            google_api_key=app.state.google_api_key,
            groq_api_key=app.state.groq_api_key,  # Groq for fast & free inference
            latex_template_path="data/reference_resume.tex",  # Use reference template
            latex_generator=app.state.latex_generator,
            pdf_converter=app.state.pdf_converter,  # For PDF generation
            scraper=app.state.url_scraper,
            notion_mcp=app.state.notion_mcp,  # Notion client for tracking
            notion_database_id=settings.NOTION_DATABASE_ID if app.state.notion_mcp else None,
            pdf_content=app.state.master_resume_content  # Pass PDF content
        )

        # Process each job
        for i, job_input in enumerate(job_data["jobs"]):
            job_data["current_index"] = i

            await websocket.send_json({
                "type": "job_start",
                "index": i,
                "total": len(job_data["jobs"]),
                "company": job_input.company_name
            })

            try:
                async for progress in orchestrator.process_job(job_input):
                    # Send progress update
                    await websocket.send_json({
                        "type": "progress",
                        "data": progress.model_dump()
                    })

                    # Send cost update
                    await websocket.send_json({
                        "type": "cost_update",
                        "data": token_tracker.get_summary()
                    })

                # Store result
                job_data["results"].append({
                    "index": i,
                    "status": "completed",
                    "costs": token_tracker.get_summary()
                })

            except Exception as e:
                logger.error(f"Job processing error: {e}")
                await websocket.send_json({
                    "type": "job_error",
                    "index": i,
                    "error": str(e)
                })
                job_data["results"].append({
                    "index": i,
                    "status": "failed",
                    "error": str(e)
                })

        # All jobs completed
        job_data["status"] = "completed"
        await websocket.send_json({
            "type": "complete",
            "total_processed": len(job_data["jobs"]),
            "total_costs": token_tracker.get_summary()
        })

    except WebSocketDisconnect:
        logger.info(f"WebSocket disconnected for job {job_id}")
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        await websocket.send_json({"type": "error", "message": str(e)})
    finally:
        if job_id in active_connections:
            del active_connections[job_id]
        await websocket.close()


# ============== Application Tracking Endpoints ==============

@app.get("/api/applications")
async def list_applications(
    status: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=100)
):
    """List tracked job applications."""
    tracking = app.state.filesystem.get_tracking_data()
    applications = tracking.get("generated", [])

    # Filter by status if provided
    if status:
        applications = [a for a in applications if a.get("status") == status]

    # Sort by date (newest first)
    applications.sort(key=lambda a: a.get("generated_at", ""), reverse=True)

    return {
        "total": len(applications),
        "applications": applications[:limit]
    }


@app.get("/api/stats/tokens")
async def get_token_stats():
    """Get aggregate token usage statistics."""
    return TokenTracker.get_aggregate_stats()


# ============== File Download Endpoints ==============

@app.get("/api/files/generated")
async def list_generated_files(
    file_type: Optional[str] = Query(None),
    company: Optional[str] = Query(None)
):
    """List generated files."""
    files = app.state.filesystem.list_generated_files(file_type, company)
    return {"files": files}


@app.get("/api/files/download/{filename}")
async def download_file(filename: str):
    """Download a generated file."""
    filepath = Path("data/generated") / filename

    if not filepath.exists():
        raise HTTPException(status_code=404, detail="File not found")

    return FileResponse(
        filepath,
        filename=filename,
        media_type="application/octet-stream"
    )


@app.get("/api/files/template")
async def get_template():
    """Get the current LaTeX template."""
    template = app.state.latex_generator.load_template()
    return {"template": template}


# ============== Reference Resume Endpoints ==============

REFERENCE_RESUME_PATH = Path("data/reference_resume.tex")


@app.post("/api/reference-resume/upload")
async def upload_reference_resume(file: UploadFile = File(...)):
    """
    Upload a reference resume (LaTeX format).

    The reference resume is used as the baseline for generating new resumes.
    It provides the candidate's actual experience, skills, and personal info.
    """
    logger.info(f"Uploading reference resume: {file.filename}")

    content = await file.read()

    # Validate it's a .tex file
    if not file.filename.endswith('.tex'):
        raise HTTPException(
            status_code=400,
            detail="Reference resume must be a LaTeX (.tex) file"
        )

    # Save the reference resume
    try:
        REFERENCE_RESUME_PATH.parent.mkdir(parents=True, exist_ok=True)
        REFERENCE_RESUME_PATH.write_bytes(content)

        # Also update the template
        template_path = Path("backend/templates/resume_template.tex")
        template_path.write_bytes(content)

        return {
            "status": "success",
            "message": "Reference resume uploaded successfully",
            "path": str(REFERENCE_RESUME_PATH),
            "size": len(content)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save resume: {e}")


@app.get("/api/reference-resume")
async def get_reference_resume():
    """Get the current reference resume content."""
    if not REFERENCE_RESUME_PATH.exists():
        raise HTTPException(status_code=404, detail="No reference resume uploaded")

    content = REFERENCE_RESUME_PATH.read_text(encoding="utf-8")
    return {
        "content": content,
        "path": str(REFERENCE_RESUME_PATH),
        "exists": True
    }


@app.delete("/api/reference-resume")
async def delete_reference_resume():
    """Delete the reference resume."""
    if REFERENCE_RESUME_PATH.exists():
        REFERENCE_RESUME_PATH.unlink()
        return {"status": "success", "message": "Reference resume deleted"}

    raise HTTPException(status_code=404, detail="No reference resume to delete")


@app.get("/api/reference-resume/status")
async def reference_resume_status():
    """Check if a reference resume is uploaded."""
    exists = REFERENCE_RESUME_PATH.exists()

    result = {
        "exists": exists,
        "path": str(REFERENCE_RESUME_PATH)
    }

    if exists:
        stat = REFERENCE_RESUME_PATH.stat()
        result["size"] = stat.st_size
        result["modified"] = stat.st_mtime

    return result


# ============== Cost Estimation Endpoint ==============

@app.get("/api/estimate/cost", response_model=CostEstimateSummary)
async def estimate_cost(job_count: int = Query(1, ge=1, le=100)):
    """
    Estimate the cost for processing jobs.

    Returns breakdown by agent and total estimated cost.
    """
    single_job = estimate_job_cost()

    # Scale for multiple jobs (with caching benefit)
    # Profile analysis is cached, so only first job pays full price
    if job_count > 1:
        profile_cost = single_job["breakdown"]["profile_analyzer"]["estimated_cost"]
        # Remove profile cost from subsequent jobs (cached)
        total = float(single_job["total_estimated_cost"].replace("$", ""))
        profile_value = float(profile_cost.replace("$", ""))
        scaled_total = total + (total - profile_value) * (job_count - 1)

        return {
            "breakdown": single_job["breakdown"],
            "total_input_tokens": single_job["total_input_tokens"] * job_count,
            "total_output_tokens": single_job["total_output_tokens"] * job_count,
            "total_estimated_cost": f"${scaled_total:.2f}",
            "cost_range": f"${scaled_total * 0.8:.2f} - ${scaled_total * 1.2:.2f}"
        }

    return single_job


# Run with: uvicorn backend.main:app --reload
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "backend.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True
    )
