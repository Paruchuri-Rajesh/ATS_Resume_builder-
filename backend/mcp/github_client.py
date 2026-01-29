"""
GitHub MCP Client Wrapper

Provides an interface to GitHub operations via MCP or direct API calls.
Handles repository listing, README fetching, and profile analysis.
"""

import logging
import asyncio
from typing import Dict, Any, List, Optional
import httpx

logger = logging.getLogger(__name__)


class GitHubMCPClient:
    """
    Client for GitHub operations.

    Can work with MCP server or directly with GitHub API.
    Includes rate limiting and error handling.
    """

    def __init__(
        self,
        token: str,
        mcp_server: Optional[Any] = None,
        rate_limit_delay: float = 0.5
    ):
        """
        Initialize GitHub client.

        Args:
            token: GitHub personal access token
            mcp_server: Optional MCP server instance
            rate_limit_delay: Delay between API calls in seconds
        """
        self.token = token
        self.mcp_server = mcp_server
        self.rate_limit_delay = rate_limit_delay
        self.base_url = "https://api.github.com"

        self._headers = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github.v3+json",
            "X-GitHub-Api-Version": "2022-11-28"
        }

        logger.info("GitHubMCPClient initialized")

    async def _make_request(
        self,
        method: str,
        endpoint: str,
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
                    **kwargs
                )

                # Rate limiting
                await asyncio.sleep(self.rate_limit_delay)

                if response.status_code == 200:
                    return response.json()
                elif response.status_code == 404:
                    logger.warning(f"Resource not found: {endpoint}")
                    return None
                else:
                    logger.error(f"GitHub API error {response.status_code}: {response.text}")
                    return None

            except Exception as e:
                logger.error(f"GitHub API request failed: {e}")
                return None

    async def get_user(self, username: str) -> Optional[Dict[str, Any]]:
        """
        Get user profile information.

        Args:
            username: GitHub username

        Returns:
            User profile data or None
        """
        if self.mcp_server:
            try:
                return await self.mcp_server.call_tool(
                    "github_get_user",
                    {"username": username}
                )
            except Exception as e:
                logger.warning(f"MCP call failed, falling back to API: {e}")

        return await self._make_request("GET", f"/users/{username}")

    async def list_repositories(
        self,
        username: str,
        sort: str = "updated",
        per_page: int = 30
    ) -> List[Dict[str, Any]]:
        """
        List user's public repositories.

        Args:
            username: GitHub username
            sort: Sort field (created, updated, pushed, full_name)
            per_page: Number of repos per page

        Returns:
            List of repository data
        """
        if self.mcp_server:
            try:
                result = await self.mcp_server.call_tool(
                    "github_list_repos",
                    {"username": username, "sort": sort, "per_page": per_page}
                )
                if result:
                    return result
            except Exception as e:
                logger.warning(f"MCP call failed, falling back to API: {e}")

        repos = await self._make_request(
            "GET",
            f"/users/{username}/repos",
            params={"sort": sort, "per_page": per_page, "type": "owner"}
        )

        if not repos:
            return []

        # Format repo data
        formatted = []
        for repo in repos:
            formatted.append({
                "name": repo.get("name"),
                "description": repo.get("description"),
                "url": repo.get("html_url"),
                "stars": repo.get("stargazers_count", 0),
                "forks": repo.get("forks_count", 0),
                "language": repo.get("language"),
                "languages": {},  # Will be fetched separately if needed
                "topics": repo.get("topics", []),
                "created_at": repo.get("created_at"),
                "updated_at": repo.get("updated_at"),
                "is_fork": repo.get("fork", False)
            })

        return formatted

    async def get_repository(
        self,
        username: str,
        repo_name: str
    ) -> Optional[Dict[str, Any]]:
        """
        Get detailed repository information.

        Args:
            username: GitHub username
            repo_name: Repository name

        Returns:
            Repository data or None
        """
        return await self._make_request("GET", f"/repos/{username}/{repo_name}")

    async def get_readme(
        self,
        username: str,
        repo_name: str
    ) -> Optional[str]:
        """
        Get repository README content.

        Args:
            username: GitHub username
            repo_name: Repository name

        Returns:
            README content as string or None
        """
        if self.mcp_server:
            try:
                result = await self.mcp_server.call_tool(
                    "github_get_readme",
                    {"owner": username, "repo": repo_name}
                )
                if result:
                    return result.get("content", "")
            except Exception as e:
                logger.debug(f"MCP readme fetch failed: {e}")

        # Try to fetch README via API
        readme_data = await self._make_request(
            "GET",
            f"/repos/{username}/{repo_name}/readme"
        )

        if readme_data:
            import base64
            content = readme_data.get("content", "")
            try:
                # README content is base64 encoded
                return base64.b64decode(content).decode("utf-8")
            except Exception as e:
                logger.warning(f"Failed to decode README: {e}")

        return None

    async def get_languages(
        self,
        username: str,
        repo_name: str
    ) -> Dict[str, int]:
        """
        Get languages used in a repository.

        Args:
            username: GitHub username
            repo_name: Repository name

        Returns:
            Dictionary of language -> bytes count
        """
        result = await self._make_request(
            "GET",
            f"/repos/{username}/{repo_name}/languages"
        )
        return result or {}

    async def get_full_profile(
        self,
        username: str,
        max_repos: int = 10
    ) -> Dict[str, Any]:
        """
        Get comprehensive profile data including repos and languages.

        Args:
            username: GitHub username
            max_repos: Maximum repositories to analyze

        Returns:
            Complete profile data
        """
        # Get user info
        user = await self.get_user(username)

        # Get repos
        repos = await self.list_repositories(username)

        # Sort by stars and take top repos
        repos = sorted(repos, key=lambda r: r.get("stars", 0), reverse=True)
        top_repos = repos[:max_repos]

        # Fetch languages and READMEs for top repos
        for repo in top_repos:
            repo_name = repo["name"]

            # Get languages
            languages = await self.get_languages(username, repo_name)
            repo["languages"] = languages

            # Get README
            readme = await self.get_readme(username, repo_name)
            if readme:
                repo["readme"] = readme[:3000]  # Limit README size

        return {
            "user": user,
            "repositories": top_repos,
            "total_repos": len(repos),
            "total_stars": sum(r.get("stars", 0) for r in repos)
        }

    async def search_repositories(
        self,
        query: str,
        sort: str = "stars",
        per_page: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Search GitHub repositories.

        Args:
            query: Search query
            sort: Sort field
            per_page: Results per page

        Returns:
            List of matching repositories
        """
        result = await self._make_request(
            "GET",
            "/search/repositories",
            params={"q": query, "sort": sort, "per_page": per_page}
        )

        if result:
            return result.get("items", [])
        return []

    def set_rate_limit(self, delay: float):
        """Update rate limit delay."""
        self.rate_limit_delay = delay
        logger.info(f"Rate limit delay set to {delay}s")
