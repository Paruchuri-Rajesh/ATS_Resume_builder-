"""
Filesystem MCP Client Wrapper

Provides file operations for the resume generation system.
Handles reading, writing, and organizing generated files.
"""

import logging
import os
import json
import shutil
from pathlib import Path
from typing import Dict, Any, List, Optional
from datetime import datetime

logger = logging.getLogger(__name__)


class FilesystemClient:
    """
    Client for filesystem operations.

    Handles all local file operations including:
    - Generated resume/cover letter management
    - Template loading
    - Tracking file management
    - Upload handling
    """

    def __init__(
        self,
        base_dir: str = ".",
        generated_dir: str = "data/generated",
        uploads_dir: str = "data/uploads",
        templates_dir: str = "backend/templates"
    ):
        """
        Initialize filesystem client.

        Args:
            base_dir: Base directory for all operations
            generated_dir: Directory for generated files
            uploads_dir: Directory for uploaded files
            templates_dir: Directory for templates
        """
        self.base_dir = Path(base_dir)
        self.generated_dir = self.base_dir / generated_dir
        self.uploads_dir = self.base_dir / uploads_dir
        self.templates_dir = self.base_dir / templates_dir

        # Ensure directories exist
        self.generated_dir.mkdir(parents=True, exist_ok=True)
        self.uploads_dir.mkdir(parents=True, exist_ok=True)
        self.templates_dir.mkdir(parents=True, exist_ok=True)

        logger.info(f"FilesystemClient initialized with base: {self.base_dir}")

    def save_generated_file(
        self,
        content: str,
        company: str,
        role: str,
        file_type: str,
        extension: str = ".tex"
    ) -> str:
        """
        Save a generated file with standardized naming.

        Args:
            content: File content
            company: Company name
            role: Job role
            file_type: Type of file (resume, cover_letter)
            extension: File extension

        Returns:
            Path to saved file
        """
        # Clean names for filename
        safe_company = self._sanitize_filename(company)
        safe_role = self._sanitize_filename(role)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        filename = f"{safe_company}_{safe_role}_{file_type}_{timestamp}{extension}"
        filepath = self.generated_dir / filename

        filepath.write_text(content, encoding="utf-8")
        logger.info(f"Saved generated file: {filepath}")

        return str(filepath)

    def save_upload(
        self,
        content: bytes,
        original_filename: str
    ) -> str:
        """
        Save an uploaded file.

        Args:
            content: File content as bytes
            original_filename: Original filename

        Returns:
            Path to saved file
        """
        # Add timestamp to prevent overwrites
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        name, ext = os.path.splitext(original_filename)
        safe_name = self._sanitize_filename(name)

        filename = f"{safe_name}_{timestamp}{ext}"
        filepath = self.uploads_dir / filename

        filepath.write_bytes(content)
        logger.info(f"Saved upload: {filepath}")

        return str(filepath)

    def load_template(self, template_name: str) -> Optional[str]:
        """
        Load a template file.

        Args:
            template_name: Name of the template file

        Returns:
            Template content or None
        """
        filepath = self.templates_dir / template_name

        if not filepath.exists():
            logger.warning(f"Template not found: {filepath}")
            return None

        return filepath.read_text(encoding="utf-8")

    def list_templates(self) -> List[Dict[str, Any]]:
        """
        List available templates.

        Returns:
            List of template info dictionaries
        """
        templates = []

        for filepath in self.templates_dir.glob("*.tex"):
            templates.append({
                "name": filepath.name,
                "path": str(filepath),
                "size": filepath.stat().st_size,
                "modified": datetime.fromtimestamp(
                    filepath.stat().st_mtime
                ).isoformat()
            })

        return templates

    def list_generated_files(
        self,
        file_type: Optional[str] = None,
        company: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        List generated files with optional filtering.

        Args:
            file_type: Filter by type (resume, cover_letter)
            company: Filter by company name

        Returns:
            List of file info dictionaries
        """
        files = []

        for filepath in self.generated_dir.glob("*"):
            if filepath.is_file():
                filename = filepath.name

                # Apply filters
                if file_type and file_type not in filename:
                    continue
                if company and self._sanitize_filename(company) not in filename:
                    continue

                files.append({
                    "name": filename,
                    "path": str(filepath),
                    "size": filepath.stat().st_size,
                    "created": datetime.fromtimestamp(
                        filepath.stat().st_ctime
                    ).isoformat()
                })

        # Sort by creation time, newest first
        files.sort(key=lambda f: f["created"], reverse=True)

        return files

    def read_file(self, filepath: str) -> Optional[str]:
        """
        Read a file's content.

        Args:
            filepath: Path to the file

        Returns:
            File content or None
        """
        path = Path(filepath)

        if not path.exists():
            logger.warning(f"File not found: {filepath}")
            return None

        # Security check - ensure within allowed directories
        if not self._is_path_allowed(path):
            logger.error(f"Access denied to path: {filepath}")
            return None

        return path.read_text(encoding="utf-8")

    def delete_file(self, filepath: str) -> bool:
        """
        Delete a file.

        Args:
            filepath: Path to the file

        Returns:
            True if deleted, False otherwise
        """
        path = Path(filepath)

        if not path.exists():
            return False

        if not self._is_path_allowed(path):
            logger.error(f"Access denied to path: {filepath}")
            return False

        path.unlink()
        logger.info(f"Deleted file: {filepath}")
        return True

    def get_tracking_data(self) -> Dict[str, Any]:
        """
        Load the tracking.json file.

        Returns:
            Tracking data dictionary
        """
        tracking_file = self.base_dir / "data" / "tracking.json"

        if not tracking_file.exists():
            return {"generated": []}

        try:
            return json.loads(tracking_file.read_text())
        except (json.JSONDecodeError, IOError) as e:
            logger.error(f"Failed to load tracking data: {e}")
            return {"generated": []}

    def save_tracking_data(self, data: Dict[str, Any]) -> bool:
        """
        Save tracking data.

        Args:
            data: Tracking data dictionary

        Returns:
            True if saved successfully
        """
        tracking_file = self.base_dir / "data" / "tracking.json"
        tracking_file.parent.mkdir(parents=True, exist_ok=True)

        try:
            tracking_file.write_text(json.dumps(data, indent=2))
            return True
        except IOError as e:
            logger.error(f"Failed to save tracking data: {e}")
            return False

    def get_token_usage(self) -> List[Dict[str, Any]]:
        """
        Load token usage history.

        Returns:
            List of token usage records
        """
        usage_file = self.base_dir / "data" / "token_usage.json"

        if not usage_file.exists():
            return []

        try:
            return json.loads(usage_file.read_text())
        except (json.JSONDecodeError, IOError) as e:
            logger.error(f"Failed to load token usage: {e}")
            return []

    def cleanup_old_files(self, days: int = 30) -> int:
        """
        Clean up files older than specified days.

        Args:
            days: Age threshold in days

        Returns:
            Number of files deleted
        """
        from datetime import timedelta

        threshold = datetime.now() - timedelta(days=days)
        deleted = 0

        for filepath in self.generated_dir.glob("*"):
            if filepath.is_file():
                file_time = datetime.fromtimestamp(filepath.stat().st_mtime)
                if file_time < threshold:
                    filepath.unlink()
                    deleted += 1

        logger.info(f"Cleaned up {deleted} old files")
        return deleted

    def _sanitize_filename(self, name: str) -> str:
        """Sanitize a string for use in filenames."""
        # Replace spaces and special chars with underscores
        safe = "".join(c if c.isalnum() else "_" for c in name)
        # Remove multiple consecutive underscores
        while "__" in safe:
            safe = safe.replace("__", "_")
        return safe.strip("_").lower()

    def _is_path_allowed(self, path: Path) -> bool:
        """Check if a path is within allowed directories."""
        try:
            resolved = path.resolve()
            allowed_dirs = [
                self.generated_dir.resolve(),
                self.uploads_dir.resolve(),
                self.templates_dir.resolve(),
                (self.base_dir / "data").resolve()
            ]

            return any(
                str(resolved).startswith(str(allowed))
                for allowed in allowed_dirs
            )
        except Exception:
            return False

    def get_disk_usage(self) -> Dict[str, Any]:
        """
        Get disk usage statistics.

        Returns:
            Dictionary with usage stats
        """
        def get_dir_size(path: Path) -> int:
            total = 0
            for entry in path.rglob("*"):
                if entry.is_file():
                    total += entry.stat().st_size
            return total

        return {
            "generated_size": get_dir_size(self.generated_dir),
            "uploads_size": get_dir_size(self.uploads_dir),
            "generated_count": len(list(self.generated_dir.glob("*"))),
            "uploads_count": len(list(self.uploads_dir.glob("*")))
        }
