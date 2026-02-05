"""Configuration management for Azure Backup MCP Server."""

from typing import Optional
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Azure subscription configuration
    azure_subscription_id: str = Field(
        ...,
        description="Comma-separated list of Azure subscription IDs",
    )
    azure_tenant_id: str = Field(..., description="Azure AD tenant ID")
    azure_client_id: Optional[str] = Field(
        None, description="Azure AD client ID for service principal auth"
    )
    azure_client_secret: Optional[str] = Field(
        None, description="Azure AD client secret for service principal auth"
    )

    # Default subscription
    default_subscription_id: Optional[str] = Field(
        None, description="Default subscription ID when not specified in tool calls"
    )

    # Server configuration
    server_host: str = Field(default="0.0.0.0", description="Server host address")
    server_port: int = Field(default=8000, description="Server port")

    # Consent configuration
    consent_json_threshold: int = Field(
        default=5,
        description="Number of resources that triggers JSON format instead of text",
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @field_validator("azure_subscription_id")
    @classmethod
    def validate_subscription_ids(cls, v: str) -> str:
        """Validate subscription ID format."""
        if not v:
            raise ValueError("At least one subscription ID must be provided")
        return v

    def get_subscription_ids(self) -> list[str]:
        """Parse and return list of subscription IDs."""
        return [sub.strip() for sub in self.azure_subscription_id.split(",") if sub.strip()]

    def get_default_subscription_id(self) -> str:
        """Get the default subscription ID."""
        if self.default_subscription_id:
            return self.default_subscription_id
        # Use first subscription as default
        return self.get_subscription_ids()[0]


# Global settings instance
settings = Settings()
