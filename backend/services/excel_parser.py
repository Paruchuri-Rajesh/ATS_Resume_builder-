"""
Excel Parser Service

Parses Excel files containing job listings for batch processing.
Supports multiple Excel formats and handles various column naming conventions.
"""

import logging
from typing import List, Dict, Any, Optional, BinaryIO
from pathlib import Path
import io

import pandas as pd

from backend.models.schemas import JobInput

logger = logging.getLogger(__name__)


# Column name mappings - handles various naming conventions
COLUMN_MAPPINGS = {
    "company_name": [
        "company_name", "company", "company name", "employer",
        "organization", "org", "firm"
    ],
    "role": [
        "role", "job_title", "title", "position", "job title",
        "job role", "job_role", "designation"
    ],
    "job_url": [
        "job_url", "url", "link", "job_link", "job link",
        "application_url", "apply_url", "job url"
    ],
    "job_description": [
        "job_description", "description", "jd", "job desc",
        "job_desc", "job description", "details"
    ]
}


class ExcelParser:
    """
    Parses Excel files containing job listings.

    Supports:
    - .xlsx (Excel 2007+)
    - .xls (Excel 97-2003)
    - .csv (Comma-separated values)

    Expected columns:
    - company_name (or variations)
    - role (or variations)
    - job_url (or variations)
    - job_description (optional)
    """

    def __init__(self):
        """Initialize the Excel parser."""
        self.column_mappings = COLUMN_MAPPINGS

    def parse(
        self,
        file_content: bytes,
        filename: str = "jobs.xlsx"
    ) -> List[JobInput]:
        """
        Parse Excel file content into JobInput objects.

        Args:
            file_content: Raw file content as bytes
            filename: Original filename (used to determine format)

        Returns:
            List of JobInput objects
        """
        logger.info(f"Parsing Excel file: {filename}")

        # Determine file format
        extension = Path(filename).suffix.lower()

        try:
            if extension == ".csv":
                df = pd.read_csv(io.BytesIO(file_content))
            elif extension in (".xlsx", ".xls"):
                df = pd.read_excel(io.BytesIO(file_content))
            else:
                # Try to auto-detect
                try:
                    df = pd.read_excel(io.BytesIO(file_content))
                except Exception:
                    df = pd.read_csv(io.BytesIO(file_content))

        except Exception as e:
            logger.error(f"Failed to parse file: {e}")
            raise ValueError(f"Failed to parse file: {e}")

        # Map columns to standard names
        df = self._normalize_columns(df)

        # Convert to JobInput objects
        jobs = self._convert_to_jobs(df)

        logger.info(f"Parsed {len(jobs)} jobs from file")
        return jobs

    def parse_file(self, filepath: str) -> List[JobInput]:
        """
        Parse an Excel file from disk.

        Args:
            filepath: Path to the file

        Returns:
            List of JobInput objects
        """
        path = Path(filepath)

        if not path.exists():
            raise FileNotFoundError(f"File not found: {filepath}")

        content = path.read_bytes()
        return self.parse(content, path.name)

    def _normalize_columns(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Normalize column names to standard format.

        Args:
            df: DataFrame with original columns

        Returns:
            DataFrame with normalized column names
        """
        # Lowercase all column names
        df.columns = [col.lower().strip() for col in df.columns]

        # Create mapping from original to standard names
        column_map = {}

        for standard_name, variations in self.column_mappings.items():
            for original_col in df.columns:
                if original_col in variations:
                    column_map[original_col] = standard_name
                    break

        # Rename columns
        df = df.rename(columns=column_map)

        return df

    def _convert_to_jobs(self, df: pd.DataFrame) -> List[JobInput]:
        """
        Convert DataFrame rows to JobInput objects.

        Args:
            df: Normalized DataFrame

        Returns:
            List of JobInput objects
        """
        jobs = []

        for _, row in df.iterrows():
            try:
                job = JobInput(
                    company_name=self._get_value(row, "company_name"),
                    role=self._get_value(row, "role"),
                    job_url=self._get_value(row, "job_url"),
                    job_description=self._get_value(row, "job_description")
                )

                # Skip rows with no usable data
                if not job.job_url and not job.job_description:
                    logger.warning(f"Skipping row with no URL or description: {row.to_dict()}")
                    continue

                jobs.append(job)

            except Exception as e:
                logger.warning(f"Failed to parse row: {e}")
                continue

        return jobs

    def _get_value(self, row: pd.Series, column: str) -> Optional[str]:
        """
        Get a value from a row, handling NaN and type conversion.

        Args:
            row: DataFrame row
            column: Column name

        Returns:
            String value or None
        """
        if column not in row:
            return None

        value = row[column]

        # Handle pandas NaN
        if pd.isna(value):
            return None

        # Convert to string and strip whitespace
        value = str(value).strip()

        # Return None for empty strings
        if not value or value.lower() == "nan":
            return None

        return value

    def validate_file(
        self,
        file_content: bytes,
        filename: str = "jobs.xlsx"
    ) -> Dict[str, Any]:
        """
        Validate an Excel file without fully parsing it.

        Args:
            file_content: Raw file content
            filename: Original filename

        Returns:
            Validation results
        """
        result = {
            "valid": False,
            "row_count": 0,
            "columns_found": [],
            "columns_missing": [],
            "errors": []
        }

        try:
            extension = Path(filename).suffix.lower()

            if extension == ".csv":
                df = pd.read_csv(io.BytesIO(file_content))
            else:
                df = pd.read_excel(io.BytesIO(file_content))

            result["row_count"] = len(df)

            # Check for required columns
            df.columns = [col.lower().strip() for col in df.columns]

            required_cols = ["company_name", "job_url"]
            optional_cols = ["role", "job_description"]

            for col_type, variations in self.column_mappings.items():
                found = False
                for variation in variations:
                    if variation in df.columns:
                        result["columns_found"].append(col_type)
                        found = True
                        break

                if not found and col_type in required_cols:
                    result["columns_missing"].append(col_type)

            result["valid"] = len(result["columns_missing"]) == 0

        except Exception as e:
            result["errors"].append(str(e))

        return result

    def get_sample_template(self) -> pd.DataFrame:
        """
        Get a sample DataFrame showing expected format.

        Returns:
            Sample DataFrame
        """
        return pd.DataFrame({
            "company_name": ["Google", "Meta", "Amazon"],
            "role": ["Software Engineer", "ML Engineer", "SDE II"],
            "job_url": [
                "https://careers.google.com/jobs/123",
                "https://www.metacareers.com/jobs/456",
                "https://amazon.jobs/en/jobs/789"
            ],
            "job_description": [
                "",  # Will be fetched from URL
                "Full job description here...",
                ""
            ]
        })

    def export_sample_template(self, filepath: str):
        """
        Export a sample template file.

        Args:
            filepath: Path to save the template
        """
        df = self.get_sample_template()

        extension = Path(filepath).suffix.lower()
        if extension == ".csv":
            df.to_csv(filepath, index=False)
        else:
            df.to_excel(filepath, index=False)

        logger.info(f"Exported sample template to {filepath}")
