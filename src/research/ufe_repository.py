"""UFE Academic Repository (DSpace) integration for literature review."""
import logging
import requests
from typing import List, Dict, Optional, TYPE_CHECKING
from dataclasses import dataclass

# Avoid circular import - import only for type checking
if TYPE_CHECKING:
    from .scholar_search import AcademicPaper

from src.utils.retry import retry_with_backoff

logger = logging.getLogger(__name__)


class UFERepositoryClient:
    """
    UFE Academic Repository (DSpace REST API) client.

    Integrates with UFE's institutional repository to search and retrieve
    academic papers, theses, and research outputs.

    Docs: DSpace REST API (https://repository.ufe.edu.mn/rest/)
    """

    BASE_URL = "https://repository.ufe.edu.mn/rest"

    def __init__(self, email: str, password: str):
        """
        Initialize UFE repository client.

        Args:
            email: UFE repository login email
            password: UFE repository login password
        """
        self.email = email
        self.password = password
        self.session_id: Optional[str] = None
        self.session = requests.Session()

    def _login(self) -> None:
        """
        Authenticate with UFE repository and obtain JSESSIONID cookie.

        Raises:
            requests.exceptions.HTTPError: If authentication fails
        """
        if self.session_id:
            # Already logged in
            return

        url = f"{self.BASE_URL}/login"
        data = {
            "email": self.email,
            "password": self.password,
        }

        logger.info("Authenticating with UFE repository")

        try:
            resp = self.session.post(url, data=data, timeout=30)
            resp.raise_for_status()

            # Extract JSESSIONID from cookies
            jsession = self.session.cookies.get("JSESSIONID")
            if not jsession:
                raise ValueError("JSESSIONID cookie not found in response")

            self.session_id = jsession
            logger.info("Successfully authenticated with UFE repository")

        except requests.exceptions.HTTPError as e:
            logger.error(f"UFE repository authentication failed: {e}")
            raise
        except Exception as e:
            logger.error(f"UFE repository login error: {e}")
            raise

    def _ensure_authenticated(self) -> None:
        """Ensure we have a valid session, login if needed."""
        if not self.session_id:
            self._login()

    @retry_with_backoff(max_retries=2, initial_delay=0.5)
    def get_all_items_with_metadata(self, limit: int = 100) -> List[Dict]:
        """
        Get all items from repository with metadata expanded.

        Args:
            limit: Maximum number of items to retrieve

        Returns:
            List of item dictionaries with full metadata
        """
        self._ensure_authenticated()

        url = f"{self.BASE_URL}/items"
        params = {"expand": "metadata", "limit": limit}

        logger.info(f"Fetching up to {limit} items from UFE repository")

        try:
            resp = self.session.get(url, params=params, timeout=30)
            resp.raise_for_status()
            items = resp.json()

            if isinstance(items, list):
                logger.info(f"Retrieved {len(items)} items")
                return items
            else:
                logger.warning(f"Unexpected response format from /items endpoint")
                return []

        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 401:
                # Session expired, retry login
                logger.warning("UFE session expired, re-authenticating")
                self.session_id = None
                self._login()
                raise  # Retry via decorator
            logger.error(f"UFE repository HTTP error: {e}")
            return []
        except Exception as e:
            logger.error(f"UFE repository request failed: {e}")
            return []

    def search_items_by_text(
        self,
        query: str,
        items: List[Dict],
        search_fields: Optional[List[str]] = None,
        min_keyword_matches: int = 1,
    ) -> List[Dict]:
        """
        Filter items by searching for query keywords in metadata fields.

        Uses keyword-based matching: splits query into keywords and matches items
        that contain at least min_keyword_matches keywords.

        Args:
            query: Search query (will be split into keywords, case-insensitive)
            items: List of items with metadata
            search_fields: Metadata fields to search (default: title, subject, abstract)
            min_keyword_matches: Minimum number of keywords that must match (default: 1)

        Returns:
            Filtered list of matching items, sorted by relevance (keyword match count)
        """
        search_fields = search_fields or ["dc.title", "dc.subject", "dc.description.abstract"]

        # Split query into keywords (filter out short words and common stopwords)
        keywords = [
            word.lower().strip()
            for word in query.split()
            if len(word.strip()) >= 2  # At least 2 characters
        ]

        if not keywords:
            logger.warning("No valid keywords extracted from query")
            return []

        logger.info(f"Searching with {len(keywords)} keywords: {keywords[:10]}{'...' if len(keywords) > 10 else ''}")

        matches_with_scores = []

        for item in items:
            metadata = item.get("metadata", [])
            if not metadata:
                continue

            # Collect all searchable text from specified fields
            searchable_text = ""
            for field in metadata:
                key = field.get("key", "")
                value = field.get("value", "")
                if key in search_fields and value:
                    searchable_text += " " + value.lower()

            if not searchable_text:
                continue

            # Count how many keywords match
            keyword_matches = sum(1 for kw in keywords if kw in searchable_text)

            if keyword_matches >= min_keyword_matches:
                matches_with_scores.append((item, keyword_matches))

        # Sort by number of keyword matches (most relevant first)
        matches_with_scores.sort(key=lambda x: x[1], reverse=True)
        matches = [item for item, score in matches_with_scores]

        logger.info(f"Text search found {len(matches)} matching items (keyword-based)")
        if matches_with_scores:
            top_scores = [score for _, score in matches_with_scores[:5]]
            logger.info(f"Top match scores (keyword counts): {top_scores}")

        return matches

    @retry_with_backoff(max_retries=2, initial_delay=0.5)
    def get_item_details(self, item_id: int) -> Optional[Dict]:
        """
        Get detailed metadata for a specific item.

        Args:
            item_id: DSpace item ID

        Returns:
            Item details dictionary or None
        """
        self._ensure_authenticated()

        url = f"{self.BASE_URL}/items/{item_id}"

        try:
            resp = self.session.get(url, timeout=30)
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            logger.warning(f"Failed to fetch UFE item {item_id}: {e}")
            return None

    def _extract_metadata_value(
        self,
        item: Dict,
        key: str,
        language: Optional[str] = None,
    ) -> Optional[str]:
        """
        Extract metadata value from DSpace item.

        DSpace metadata format:
        {
            "metadata": [
                {"key": "dc.title", "value": "...", "language": "en"},
                ...
            ]
        }

        Args:
            item: DSpace item dictionary
            key: Metadata key (e.g., "dc.title")
            language: Optional language filter

        Returns:
            First matching metadata value or None
        """
        metadata = item.get("metadata", [])
        for field in metadata:
            if field.get("key") == key:
                if language is None or field.get("language") == language:
                    return field.get("value")
        return None

    def _extract_metadata_values(
        self,
        item: Dict,
        key: str,
    ) -> List[str]:
        """
        Extract all metadata values for a given key.

        Args:
            item: DSpace item dictionary
            key: Metadata key

        Returns:
            List of values
        """
        metadata = item.get("metadata", [])
        values = []
        for field in metadata:
            if field.get("key") == key:
                value = field.get("value")
                if value:
                    values.append(value)
        return values

    def _parse_year(self, date_string: Optional[str]) -> Optional[int]:
        """
        Extract year from DSpace date string.

        Args:
            date_string: Date in format like "2023-05-15" or "2023"

        Returns:
            Year as integer or None
        """
        if not date_string:
            return None
        try:
            # Extract first 4 digits
            year_str = date_string[:4]
            return int(year_str)
        except (ValueError, IndexError):
            return None

    def convert_to_academic_paper(self, item: Dict) -> Optional['AcademicPaper']:
        """
        Convert DSpace item to standardized AcademicPaper format.

        Args:
            item: DSpace item dictionary

        Returns:
            AcademicPaper object or None if conversion fails
        """
        # Import here to avoid circular import
        from .scholar_search import AcademicPaper

        try:
            # Extract core metadata
            title = (
                self._extract_metadata_value(item, "dc.title", "en")
                or self._extract_metadata_value(item, "dc.title")
                or "Untitled"
            )

            # Authors
            authors = self._extract_metadata_values(item, "dc.contributor.author")
            if not authors:
                authors = self._extract_metadata_values(item, "dc.creator")

            # Abstract
            abstract = (
                self._extract_metadata_value(item, "dc.description.abstract", "en")
                or self._extract_metadata_value(item, "dc.description.abstract")
                or self._extract_metadata_value(item, "dc.description")
            )

            # Publication date/year
            date_issued = self._extract_metadata_value(item, "dc.date.issued")
            year = self._parse_year(date_issued)

            # DOI (if available)
            doi = self._extract_metadata_value(item, "dc.identifier.doi")

            # Handle/URL
            handle = item.get("handle")

            # The public UI for UFE's DSpace instance is served under /xmlui.
            # Direct /handle/{handle} links return 404, so we point results to
            # the xmlui route to keep links clickable in reports.
            url = f"https://repository.ufe.edu.mn/xmlui/handle/{handle}" if handle else ""

            # Publisher/Venue
            venue = (
                self._extract_metadata_value(item, "dc.publisher")
                or self._extract_metadata_value(item, "dc.source")
            )

            # Type
            item_type = self._extract_metadata_value(item, "dc.type")

            paper = AcademicPaper(
                title=title,
                authors=authors or ["Unknown"],
                year=year,
                abstract=abstract,
                citation_count=0,  # DSpace doesn't typically track citations
                doi=doi,
                url=url,
                source="ufe_repository",
                venue=venue or f"UFE Repository ({item_type})" if item_type else "UFE Repository",
            )

            return paper

        except Exception as e:
            logger.error(f"Failed to convert UFE item to AcademicPaper: {e}")
            return None

    def search(
        self,
        query: str,
        max_results: int = 5,
        search_fields: Optional[List[str]] = None,
        fetch_limit: int = 200,
    ) -> List['AcademicPaper']:
        """
        Search UFE repository and return standardized academic papers.

        Args:
            query: Search query (will search in title, subject, abstract by default)
            max_results: Maximum number of results to return
            search_fields: Metadata fields to search (defaults to title, subject, abstract)
            fetch_limit: Number of items to fetch from repository for searching

        Returns:
            List of AcademicPaper objects
        """
        # Import here to avoid circular import
        from .scholar_search import AcademicPaper

        # Default search fields
        search_fields = search_fields or ["dc.title", "dc.subject", "dc.description.abstract"]

        try:
            # Fetch items with metadata
            all_items = self.get_all_items_with_metadata(limit=fetch_limit)

            # Filter by search query
            matching_items = self.search_items_by_text(
                query=query,
                items=all_items,
                search_fields=search_fields,
            )

            # Convert to AcademicPaper format
            papers: List[AcademicPaper] = []
            for item in matching_items[:max_results]:
                paper = self.convert_to_academic_paper(item)
                if paper:
                    papers.append(paper)

            logger.info(f"UFE repository search completed: {len(papers)} papers found")
            return papers

        except Exception as e:
            logger.error(f"UFE repository search failed: {e}")
            return []
