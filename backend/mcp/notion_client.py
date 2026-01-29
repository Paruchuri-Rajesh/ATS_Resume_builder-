"""
Notion MCP Client Wrapper

Provides an interface to Notion operations via MCP or direct API calls.
Handles database queries, page creation, and updates for application tracking.
"""

import logging
import asyncio
from typing import Dict, Any, List, Optional
import httpx

logger = logging.getLogger(__name__)


class NotionMCPClient:
    """
    Client for Notion operations.

    Can work with MCP server or directly with Notion API.
    Supports database operations for application tracking.
    """

    def __init__(
        self,
        api_key: str,
        database_id: str,
        mcp_server: Optional[Any] = None,
        rate_limit_delay: float = 0.3
    ):
        """
        Initialize Notion client.

        Args:
            api_key: Notion integration API key
            database_id: ID of the tracking database
            mcp_server: Optional MCP server instance
            rate_limit_delay: Delay between API calls in seconds
        """
        self.api_key = api_key
        self.database_id = database_id
        self.mcp_server = mcp_server
        self.rate_limit_delay = rate_limit_delay
        self.base_url = "https://api.notion.com/v1"

        self._headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Notion-Version": "2022-06-28"
        }

        logger.info(f"NotionMCPClient initialized with database: {database_id[:8]}...")

    async def _make_request(
        self,
        method: str,
        endpoint: str,
        json_data: Optional[Dict] = None,
        **kwargs
    ) -> Optional[Dict[str, Any]]:
        """Make an API request with rate limiting."""
        url = f"{self.base_url}{endpoint}"

        async with httpx.AsyncClient() as client:
            try:
                response = await client.request(
                    method,
                    url,
                    headers=self._headers,
                    json=json_data,
                    **kwargs
                )

                # Rate limiting
                await asyncio.sleep(self.rate_limit_delay)

                if response.status_code in (200, 201):
                    return response.json()
                else:
                    logger.error(f"Notion API error {response.status_code}: {response.text}")
                    return None

            except Exception as e:
                logger.error(f"Notion API request failed: {e}")
                return None

    async def create_page(
        self,
        database_id: Optional[str] = None,
        properties: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        """
        Create a new page in a database.

        Args:
            database_id: Database ID (uses default if not provided)
            properties: Page properties in Notion format

        Returns:
            Created page data with id and url
        """
        db_id = database_id or self.database_id

        if self.mcp_server:
            try:
                return await self.mcp_server.call_tool(
                    "notion_create_page",
                    {"database_id": db_id, "properties": properties}
                )
            except Exception as e:
                logger.warning(f"MCP call failed, falling back to API: {e}")

        payload = {
            "parent": {"database_id": db_id},
            "properties": properties
        }

        result = await self._make_request("POST", "/pages", json_data=payload)

        if result:
            return {
                "id": result.get("id"),
                "url": result.get("url"),
                "created_time": result.get("created_time")
            }

        return {"id": "", "url": ""}

    async def update_page(
        self,
        page_id: str,
        properties: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """
        Update an existing page.

        Args:
            page_id: The page ID to update
            properties: Properties to update

        Returns:
            Updated page data or None
        """
        if self.mcp_server:
            try:
                return await self.mcp_server.call_tool(
                    "notion_update_page",
                    {"page_id": page_id, "properties": properties}
                )
            except Exception as e:
                logger.warning(f"MCP call failed, falling back to API: {e}")

        result = await self._make_request(
            "PATCH",
            f"/pages/{page_id}",
            json_data={"properties": properties}
        )

        return result

    async def query_database(
        self,
        database_id: Optional[str] = None,
        filter: Optional[Dict] = None,
        sorts: Optional[List[Dict]] = None,
        page_size: int = 100
    ) -> Dict[str, Any]:
        """
        Query a database.

        Args:
            database_id: Database ID (uses default if not provided)
            filter: Notion filter object
            sorts: List of sort objects
            page_size: Number of results per page

        Returns:
            Query results with 'results' list
        """
        db_id = database_id or self.database_id

        if self.mcp_server:
            try:
                return await self.mcp_server.call_tool(
                    "notion_query_database",
                    {
                        "database_id": db_id,
                        "filter": filter,
                        "sorts": sorts,
                        "page_size": page_size
                    }
                )
            except Exception as e:
                logger.warning(f"MCP call failed, falling back to API: {e}")

        payload = {"page_size": page_size}
        if filter:
            payload["filter"] = filter
        if sorts:
            payload["sorts"] = sorts

        result = await self._make_request(
            "POST",
            f"/databases/{db_id}/query",
            json_data=payload
        )

        return result or {"results": []}

    async def get_page(self, page_id: str) -> Optional[Dict[str, Any]]:
        """
        Get a page by ID.

        Args:
            page_id: The page ID

        Returns:
            Page data or None
        """
        return await self._make_request("GET", f"/pages/{page_id}")

    async def get_database(
        self,
        database_id: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        """
        Get database schema and info.

        Args:
            database_id: Database ID (uses default if not provided)

        Returns:
            Database info or None
        """
        db_id = database_id or self.database_id
        return await self._make_request("GET", f"/databases/{db_id}")

    async def create_tracking_entry(
        self,
        company: str,
        role: str,
        status: str = "Applied",
        date_applied: str = None,
        resume_link: str = None,
        cover_letter_link: str = None,
        jd_summary: str = None,
        notes: str = None
    ) -> Dict[str, Any]:
        """
        Create a job application tracking entry.

        Convenience method that formats properties correctly.

        Args:
            company: Company name
            role: Job title
            status: Application status
            date_applied: Date in YYYY-MM-DD format
            resume_link: Link to resume
            cover_letter_link: Link to cover letter
            jd_summary: Brief JD summary
            notes: Additional notes

        Returns:
            Created page data
        """
        from datetime import datetime

        if not date_applied:
            date_applied = datetime.now().strftime("%Y-%m-%d")

        properties = {
            "Company": {"title": [{"text": {"content": company}}]},
            "Role": {"rich_text": [{"text": {"content": role}}]},
            "Status": {"select": {"name": status}},
            "Date Applied": {"date": {"start": date_applied}},
        }

        if resume_link:
            properties["Resume"] = {"url": resume_link}

        if cover_letter_link:
            properties["Cover Letter"] = {"url": cover_letter_link}

        if jd_summary:
            properties["JD Summary"] = {
                "rich_text": [{"text": {"content": jd_summary[:2000]}}]
            }

        if notes:
            properties["Notes"] = {
                "rich_text": [{"text": {"content": notes[:2000]}}]
            }

        return await self.create_page(properties=properties)

    async def update_application_status(
        self,
        page_id: str,
        new_status: str,
        notes: str = None
    ) -> bool:
        """
        Update the status of a job application.

        Args:
            page_id: The page ID to update
            new_status: New status value
            notes: Optional notes to add

        Returns:
            True if successful, False otherwise
        """
        properties = {
            "Status": {"select": {"name": new_status}}
        }

        if notes:
            properties["Notes"] = {
                "rich_text": [{"text": {"content": notes}}]
            }

        result = await self.update_page(page_id, properties)
        return result is not None

    async def get_applications_by_status(
        self,
        status: str,
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        """
        Get applications filtered by status.

        Args:
            status: Status to filter by
            limit: Maximum results

        Returns:
            List of application pages
        """
        filter_obj = {
            "property": "Status",
            "select": {"equals": status}
        }

        result = await self.query_database(
            filter=filter_obj,
            sorts=[{"property": "Date Applied", "direction": "descending"}],
            page_size=limit
        )

        return result.get("results", [])

    async def get_recent_applications(
        self,
        limit: int = 20
    ) -> List[Dict[str, Any]]:
        """
        Get most recent applications.

        Args:
            limit: Maximum results

        Returns:
            List of recent application pages
        """
        result = await self.query_database(
            sorts=[{"property": "Date Applied", "direction": "descending"}],
            page_size=limit
        )

        return result.get("results", [])

    def set_rate_limit(self, delay: float):
        """Update rate limit delay."""
        self.rate_limit_delay = delay
        logger.info(f"Notion rate limit delay set to {delay}s")
