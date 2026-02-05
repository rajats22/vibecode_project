"""Authentication management for Azure services."""

from typing import Optional, Dict
from azure.identity import DefaultAzureCredential, ClientSecretCredential
from azure.core.credentials import TokenCredential
from src.config import settings
import structlog

logger = structlog.get_logger(__name__)


class AzureAuthManager:
    """Manages Azure authentication and credentials."""

    def __init__(self):
        """Initialize the authentication manager."""
        self._credentials: Dict[str, TokenCredential] = {}
        self._primary_credential: Optional[TokenCredential] = None

    def get_credential(self, subscription_id: Optional[str] = None) -> TokenCredential:
        """
        Get Azure credential for the specified subscription.

        Args:
            subscription_id: Optional subscription ID (uses default if not provided)

        Returns:
            Azure TokenCredential instance
        """
        if subscription_id and subscription_id in self._credentials:
            return self._credentials[subscription_id]

        if self._primary_credential:
            return self._primary_credential

        # Initialize credential based on configuration
        if settings.azure_client_id and settings.azure_client_secret:
            logger.info("Using ClientSecretCredential for authentication")
            credential = ClientSecretCredential(
                tenant_id=settings.azure_tenant_id,
                client_id=settings.azure_client_id,
                client_secret=settings.azure_client_secret,
            )
        else:
            logger.info("Using DefaultAzureCredential for authentication")
            credential = DefaultAzureCredential()

        self._primary_credential = credential

        if subscription_id:
            self._credentials[subscription_id] = credential

        return credential

    def get_access_token(
        self, subscription_id: Optional[str] = None, scopes: Optional[list[str]] = None
    ) -> str:
        """
        Get an access token for Azure Management API.

        Args:
            subscription_id: Optional subscription ID
            scopes: Optional list of scopes (defaults to Azure Management API)

        Returns:
            Access token string
        """
        if scopes is None:
            scopes = ["https://management.azure.com/.default"]

        credential = self.get_credential(subscription_id)
        token = credential.get_token(*scopes)
        return token.token

    def get_auxiliary_token(self, target_subscription_id: str) -> str:
        """
        Get an auxiliary token for cross-subscription operations.

        This token is used in the x-ms-authorization-auxiliary header
        for operations that span multiple subscriptions.

        Args:
            target_subscription_id: Target subscription ID

        Returns:
            Bearer token string for the auxiliary header
        """
        token = self.get_access_token(target_subscription_id)
        return f"Bearer {token}"


# Global authentication manager instance
auth_manager = AzureAuthManager()
