"""
URL Scraper Service using rtrvr.ai API

Scrapes job descriptions from various career pages and job boards
using rtrvr.ai's powerful web scraping infrastructure.
"""

import logging
import asyncio
import re
from typing import Dict, Any, Optional, List

import httpx

logger = logging.getLogger(__name__)

# rtrvr.ai API configuration
RTRVR_API_URL = "https://api.rtrvr.ai/scrape"


class URLScraper:
    """
    Scrapes job descriptions from URLs using rtrvr.ai API.

    Features:
    - Uses rtrvr.ai's browser infrastructure for reliable scraping
    - Handles JavaScript-rendered pages automatically
    - Parallel scraping for multiple URLs
    - Automatic content extraction and cleaning
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        timeout: float = 60.0
    ):
        """
        Initialize URL scraper with rtrvr.ai.

        Args:
            api_key: rtrvr.ai API key
            timeout: Request timeout in seconds
        """
        self.api_key = api_key
        self.timeout = timeout

        if not api_key:
            logger.warning("No rtrvr.ai API key provided - scraping will be disabled")

    async def fetch(self, url: str) -> str:
        """
        Fetch and extract job description from URL using rtrvr.ai.

        Args:
            url: Job posting URL

        Returns:
            Extracted job description text
        """
        if not self.api_key:
            logger.error("Cannot fetch URL: rtrvr.ai API key not configured")
            return ""

        logger.info(f"Fetching job description from: {url}")

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(
                    RTRVR_API_URL,
                    headers={
                        "Authorization": f"Bearer {self.api_key}",
                        "Content-Type": "application/json"
                    },
                    json={
                        "urls": [url],
                        "response": {
                            "inlineOutputMaxBytes": 1048576  # 1MB max
                        }
                    }
                )

                if response.status_code == 200:
                    data = response.json()
                    text = self._extract_text_from_response(data)
                    if text and len(text) > 100:
                        logger.info(f"Successfully scraped {len(text)} chars from {url}")
                        return self._clean_text(text)
                    else:
                        logger.warning(f"Insufficient content extracted from {url}")
                        return ""
                else:
                    logger.error(f"rtrvr.ai API error: {response.status_code} - {response.text}")
                    return ""

        except httpx.TimeoutException:
            logger.error(f"Timeout fetching URL: {url}")
            return ""
        except Exception as e:
            logger.error(f"Failed to scrape URL {url}: {e}")
            return ""

    def _extract_text_from_response(self, data: Dict[str, Any]) -> str:
        """Extract text content from rtrvr.ai API response."""
        try:
            # rtrvr.ai returns results in a specific format
            # Handle different response structures
            if isinstance(data, dict):
                # Check for results array
                if "results" in data and isinstance(data["results"], list):
                    for result in data["results"]:
                        if "content" in result:
                            return result["content"]
                        if "text" in result:
                            return result["text"]
                        if "markdown" in result:
                            return result["markdown"]

                # Check for direct content/text fields
                if "content" in data:
                    return data["content"]
                if "text" in data:
                    return data["text"]
                if "markdown" in data:
                    return data["markdown"]

                # Check for nested data structure
                if "data" in data:
                    return self._extract_text_from_response(data["data"])

            elif isinstance(data, list) and len(data) > 0:
                return self._extract_text_from_response(data[0])

            # Log the response structure for debugging
            logger.debug(f"rtrvr.ai response structure: {list(data.keys()) if isinstance(data, dict) else type(data)}")
            return str(data) if data else ""

        except Exception as e:
            logger.error(f"Error extracting text from response: {e}")
            return ""

    def _clean_text(self, text: str) -> str:
        """Clean extracted text."""
        # Remove excessive whitespace
        text = re.sub(r'\s+', ' ', text)

        # Remove common noise patterns
        noise_patterns = [
            r'Cookie\s*(Policy|Settings|Consent)',
            r'Privacy\s*Policy',
            r'Terms\s*(of\s*Service|and\s*Conditions)',
            r'Sign\s*up\s*for\s*job\s*alerts',
            r'Apply\s*(Now|Today)',
            r'Share\s*this\s*job',
            r'Report\s*this\s*job',
        ]

        for pattern in noise_patterns:
            text = re.sub(pattern, '', text, flags=re.IGNORECASE)

        return text.strip()

    async def fetch_multiple(
        self,
        urls: List[str],
        concurrency: int = 5
    ) -> Dict[str, str]:
        """
        Fetch multiple URLs using rtrvr.ai's parallel processing.

        rtrvr.ai can handle multiple URLs in a single request,
        executing them in parallel across their infrastructure.

        Args:
            urls: List of URLs to fetch
            concurrency: Maximum URLs per batch

        Returns:
            Dictionary mapping URL to content
        """
        if not self.api_key:
            logger.error("Cannot fetch URLs: rtrvr.ai API key not configured")
            return {url: "" for url in urls}

        results = {}

        # rtrvr.ai supports batch requests
        try:
            async with httpx.AsyncClient(timeout=self.timeout * 2) as client:
                response = await client.post(
                    RTRVR_API_URL,
                    headers={
                        "Authorization": f"Bearer {self.api_key}",
                        "Content-Type": "application/json"
                    },
                    json={
                        "urls": urls,
                        "response": {
                            "inlineOutputMaxBytes": 1048576
                        }
                    }
                )

                if response.status_code == 200:
                    data = response.json()

                    # Parse batch results
                    if "results" in data and isinstance(data["results"], list):
                        for i, result in enumerate(data["results"]):
                            if i < len(urls):
                                text = ""
                                if "content" in result:
                                    text = result["content"]
                                elif "text" in result:
                                    text = result["text"]
                                elif "markdown" in result:
                                    text = result["markdown"]
                                results[urls[i]] = self._clean_text(text) if text else ""
                else:
                    logger.error(f"Batch scrape failed: {response.status_code}")

        except Exception as e:
            logger.error(f"Batch scrape error: {e}")

        # Fill in any missing results with empty strings
        for url in urls:
            if url not in results:
                results[url] = ""

        return results

    def extract_job_info(self, text: str, url: str) -> Dict[str, Any]:
        """
        Extract structured job information from scraped text.

        This is a basic extraction - the JDFetcherAgent will do
        more sophisticated parsing with an LLM.

        Args:
            text: Scraped text content
            url: Source URL

        Returns:
            Dictionary with basic job info
        """
        return {
            "description": text,
            "source_url": url,
            "company": None,
            "title": None
        }

    async def close(self):
        """Clean up resources (no-op for API-based scraper)."""
        pass
