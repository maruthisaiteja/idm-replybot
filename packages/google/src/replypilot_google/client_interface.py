from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

class GoogleAPIError(Exception):
    """Base exception for Google Business Profile API errors."""
    def __init__(self, message: str, status_code: int = 500, error_details: Optional[Dict[str, Any]] = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.error_details = error_details or {}

class GoogleAuthError(GoogleAPIError):
    """Raised when token exchange or authentication fails."""
    def __init__(self, message: str = "Invalid or expired Google OAuth credentials", error_details: Optional[Dict[str, Any]] = None):
        super().__init__(message, status_code=401, error_details=error_details)

class GoogleRateLimitError(GoogleAPIError):
    """Raised when GBP quota or rate limit (HTTP 429) is exceeded."""
    def __init__(self, message: str = "Google API rate limit exceeded", retry_after_seconds: int = 60):
        super().__init__(message, status_code=429, error_details={"retry_after": retry_after_seconds})
        self.retry_after_seconds = retry_after_seconds

class GoogleNotFoundError(GoogleAPIError):
    """Raised when requested account, location, or review is not found."""
    def __init__(self, message: str = "Resource not found on Google Business Profile"):
        super().__init__(message, status_code=404)

class IGoogleBusinessProfileClient(ABC):
    """
    Abstract interface for Google Business Profile API client.
    Supports OAuth flow, account/location discovery, review management,
    reply publishing, and Cloud Pub/Sub webhook registration.
    """

    @abstractmethod
    def get_oauth_url(self, state: str, redirect_uri: str) -> str:
        """Generate Google OAuth 2.0 authorization URL."""
        pass

    @abstractmethod
    def exchange_code(self, code: str, redirect_uri: str) -> Dict[str, Any]:
        """Exchange authorization code for access and refresh tokens."""
        pass

    @abstractmethod
    def refresh_token(self, refresh_token: str) -> Dict[str, Any]:
        """Use refresh token to acquire a fresh access token."""
        pass

    @abstractmethod
    def list_accounts(self, access_token: str) -> List[Dict[str, Any]]:
        """List Google Business Profile accounts accessible by the token."""
        pass

    @abstractmethod
    def list_locations(
        self,
        access_token: str,
        account_id: str,
        page_size: int = 100,
        page_token: Optional[str] = None,
    ) -> Dict[str, Any]:
        """List locations under a specific Google Business Profile account."""
        pass

    @abstractmethod
    def list_reviews(
        self,
        access_token: str,
        account_id: str,
        location_id: str,
        page_size: int = 50,
        page_token: Optional[str] = None,
    ) -> Dict[str, Any]:
        """List customer reviews for a location with pagination."""
        pass

    @abstractmethod
    def get_review(
        self,
        access_token: str,
        account_id: str,
        location_id: str,
        review_id: str,
    ) -> Dict[str, Any]:
        """Retrieve single review details."""
        pass

    @abstractmethod
    def update_reply(
        self,
        access_token: str,
        account_id: str,
        location_id: str,
        review_id: str,
        reply_text: str,
    ) -> Dict[str, Any]:
        """Create or update a reply to a review."""
        pass

    @abstractmethod
    def delete_reply(
        self,
        access_token: str,
        account_id: str,
        location_id: str,
        review_id: str,
    ) -> bool:
        """Delete an existing review reply."""
        pass

    @abstractmethod
    def setup_pubsub_notifications(
        self,
        access_token: str,
        account_id: str,
        topic_name: str,
    ) -> Dict[str, Any]:
        """Configure Cloud Pub/Sub notification settings for new/updated reviews."""
        pass
