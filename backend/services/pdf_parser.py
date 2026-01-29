"""
PDF Parser Service

Extracts text content from PDF files containing resumes, portfolios,
and project lists. Used to analyze candidate experience for resume generation.
"""

import logging
import re
from pathlib import Path
from typing import Dict, Any, List, Optional

import fitz  # PyMuPDF - better than PyPDF2 for text extraction

logger = logging.getLogger(__name__)


class PDFParser:
    """
    Parses PDF documents to extract structured information about
    projects, experience, skills, and education.
    """

    def __init__(self):
        """Initialize PDF parser."""
        logger.info("PDFParser initialized")

    def extract_text(self, pdf_path: str) -> str:
        """
        Extract all text content from a PDF file.

        Args:
            pdf_path: Path to the PDF file

        Returns:
            Extracted text content
        """
        try:
            doc = fitz.open(pdf_path)
            text = ""
            for page in doc:
                text += page.get_text()
            doc.close()
            return text.strip()
        except Exception as e:
            logger.error(f"Failed to extract text from PDF: {e}")
            return ""

    def extract_text_from_bytes(self, pdf_bytes: bytes) -> str:
        """
        Extract text from PDF bytes (for uploaded files).

        Args:
            pdf_bytes: PDF file content as bytes

        Returns:
            Extracted text content
        """
        try:
            doc = fitz.open(stream=pdf_bytes, filetype="pdf")
            text = ""
            for page in doc:
                text += page.get_text()
            doc.close()
            return text.strip()
        except Exception as e:
            logger.error(f"Failed to extract text from PDF bytes: {e}")
            return ""

    def parse_resume(self, pdf_path: str) -> Dict[str, Any]:
        """
        Parse a resume PDF and extract structured information.

        Args:
            pdf_path: Path to the resume PDF

        Returns:
            Dictionary with extracted resume sections
        """
        text = self.extract_text(pdf_path)
        return self._parse_resume_text(text)

    def parse_resume_from_bytes(self, pdf_bytes: bytes) -> Dict[str, Any]:
        """
        Parse resume from PDF bytes.

        Args:
            pdf_bytes: PDF file content as bytes

        Returns:
            Dictionary with extracted resume sections
        """
        text = self.extract_text_from_bytes(pdf_bytes)
        return self._parse_resume_text(text)

    def _parse_resume_text(self, text: str) -> Dict[str, Any]:
        """
        Parse resume text and extract structured sections.

        Args:
            text: Raw text content from PDF

        Returns:
            Dictionary with sections like experience, projects, skills, education
        """
        if not text:
            return {}

        # Common section headers (case-insensitive)
        section_patterns = {
            "summary": r"(?:summary|objective|profile|about)",
            "experience": r"(?:experience|work\s*history|employment|professional\s*experience)",
            "projects": r"(?:projects|personal\s*projects|academic\s*projects|portfolio)",
            "education": r"(?:education|academic|qualifications)",
            "skills": r"(?:skills|technical\s*skills|technologies|competencies)",
            "certifications": r"(?:certifications|certificates|credentials)",
        }

        result = {
            "raw_text": text,
            "sections": {},
            "contact_info": self._extract_contact_info(text),
        }

        # Try to split by section headers
        lines = text.split('\n')
        current_section = "header"
        current_content = []

        for line in lines:
            line_stripped = line.strip()
            if not line_stripped:
                continue

            # Check if this line is a section header
            found_section = None
            for section_name, pattern in section_patterns.items():
                if re.match(f"^{pattern}$", line_stripped, re.IGNORECASE):
                    found_section = section_name
                    break

            if found_section:
                # Save previous section
                if current_content:
                    result["sections"][current_section] = '\n'.join(current_content)
                current_section = found_section
                current_content = []
            else:
                current_content.append(line_stripped)

        # Save last section
        if current_content:
            result["sections"][current_section] = '\n'.join(current_content)

        # Extract projects as structured list
        result["projects"] = self._extract_projects(result.get("sections", {}).get("projects", ""))

        # Extract experience as structured list
        result["experience"] = self._extract_experience(result.get("sections", {}).get("experience", ""))

        # Extract skills
        result["skills"] = self._extract_skills(result.get("sections", {}).get("skills", ""))

        return result

    def _extract_contact_info(self, text: str) -> Dict[str, str]:
        """Extract contact information from resume text."""
        contact = {}

        # Email
        email_match = re.search(r'[\w\.-]+@[\w\.-]+\.\w+', text)
        if email_match:
            contact["email"] = email_match.group()

        # Phone
        phone_match = re.search(r'[\d\-\(\)\s]{10,}', text)
        if phone_match:
            contact["phone"] = phone_match.group().strip()

        # LinkedIn
        linkedin_match = re.search(r'linkedin\.com/in/[\w\-]+', text, re.IGNORECASE)
        if linkedin_match:
            contact["linkedin"] = linkedin_match.group()

        # GitHub
        github_match = re.search(r'github\.com/[\w\-]+', text, re.IGNORECASE)
        if github_match:
            contact["github"] = github_match.group()

        return contact

    def _extract_projects(self, projects_text: str) -> List[Dict[str, Any]]:
        """
        Extract structured project information from projects section.

        Args:
            projects_text: Text content of projects section

        Returns:
            List of project dictionaries
        """
        if not projects_text:
            return []

        projects = []
        current_project = None

        lines = projects_text.split('\n')

        for line in lines:
            line = line.strip()
            if not line:
                continue

            # Check if this is a project title (usually bold or starts with bullet/date)
            # Project titles often have dates like "Jan 2024 - Jun 2024"
            if re.search(r'\d{4}', line) and len(line) < 100:
                # This might be a project header
                if current_project:
                    projects.append(current_project)

                current_project = {
                    "title": line,
                    "description": [],
                    "technologies": [],
                    "achievements": []
                }
            elif current_project:
                # Add to current project description
                current_project["description"].append(line)

                # Try to extract technologies mentioned
                tech_keywords = [
                    "Python", "Java", "JavaScript", "TypeScript", "React", "Flask",
                    "FastAPI", "Django", "TensorFlow", "PyTorch", "Keras", "AWS",
                    "Docker", "Kubernetes", "SQL", "MySQL", "PostgreSQL", "MongoDB",
                    "Redis", "Kafka", "Airflow", "Snowflake", "dbt", "Pandas",
                    "NumPy", "Scikit-learn", "OpenAI", "LLM", "RAG", "REST API"
                ]
                for tech in tech_keywords:
                    if tech.lower() in line.lower() and tech not in current_project["technologies"]:
                        current_project["technologies"].append(tech)

                # Extract achievements (lines with percentages or numbers)
                if re.search(r'\d+%|\d+\+|\d+x|reduced|improved|achieved|increased|decreased', line, re.IGNORECASE):
                    current_project["achievements"].append(line)

        # Don't forget the last project
        if current_project:
            projects.append(current_project)

        # Clean up descriptions
        for project in projects:
            project["description"] = ' '.join(project["description"])

        return projects

    def _extract_experience(self, experience_text: str) -> List[Dict[str, Any]]:
        """
        Extract structured work experience from experience section.

        Args:
            experience_text: Text content of experience section

        Returns:
            List of experience dictionaries
        """
        if not experience_text:
            return []

        experiences = []
        current_exp = None

        lines = experience_text.split('\n')

        for line in lines:
            line = line.strip()
            if not line:
                continue

            # Check for job title patterns (usually has date range)
            date_match = re.search(r'(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s*\d{4}\s*[-–]\s*(Present|\w+\s*\d{4})', line, re.IGNORECASE)

            if date_match:
                if current_exp:
                    experiences.append(current_exp)

                current_exp = {
                    "title": line.replace(date_match.group(), '').strip(),
                    "dates": date_match.group(),
                    "company": "",
                    "responsibilities": [],
                    "achievements": []
                }
            elif current_exp:
                # Add to responsibilities or achievements
                if re.search(r'\d+%|\d+\+|reduced|improved|achieved|increased', line, re.IGNORECASE):
                    current_exp["achievements"].append(line)
                else:
                    current_exp["responsibilities"].append(line)

        if current_exp:
            experiences.append(current_exp)

        return experiences

    def _extract_skills(self, skills_text: str) -> Dict[str, List[str]]:
        """
        Extract and categorize skills from skills section.

        Args:
            skills_text: Text content of skills section

        Returns:
            Dictionary with categorized skills
        """
        if not skills_text:
            return {}

        skills = {
            "languages": [],
            "frameworks": [],
            "tools": [],
            "databases": [],
            "cloud": [],
            "ml_ai": [],
            "other": []
        }

        # Common skill keywords by category
        skill_categories = {
            "languages": ["Python", "Java", "JavaScript", "TypeScript", "C++", "C", "Go", "Rust", "Ruby", "PHP", "R", "Scala", "SQL"],
            "frameworks": ["React", "Vue", "Angular", "Flask", "FastAPI", "Django", "Spring", "Express", "Next.js", "Node.js"],
            "tools": ["Docker", "Kubernetes", "Git", "Jenkins", "Terraform", "Ansible", "CI/CD", "Linux", "Airflow", "dbt"],
            "databases": ["MySQL", "PostgreSQL", "MongoDB", "Redis", "Snowflake", "Elasticsearch", "DynamoDB", "Cassandra"],
            "cloud": ["AWS", "GCP", "Azure", "Lambda", "EC2", "S3", "Cloud Functions"],
            "ml_ai": ["TensorFlow", "PyTorch", "Keras", "Scikit-learn", "Pandas", "NumPy", "LLM", "RAG", "OpenAI", "Hugging Face", "MLflow"]
        }

        text_lower = skills_text.lower()

        for category, keywords in skill_categories.items():
            for keyword in keywords:
                if keyword.lower() in text_lower and keyword not in skills[category]:
                    skills[category].append(keyword)

        return skills


# Singleton instance
_pdf_parser = None

def get_pdf_parser() -> PDFParser:
    """Get or create PDF parser singleton."""
    global _pdf_parser
    if _pdf_parser is None:
        _pdf_parser = PDFParser()
    return _pdf_parser
