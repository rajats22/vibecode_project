"""Input validation utilities."""

import re
from typing import Optional
from datetime import datetime


class ValidationError(Exception):
    """Validation error exception."""

    pass


def validate_subscription_id(subscription_id: str) -> bool:
    """
    Validate Azure subscription ID format.

    Args:
        subscription_id: Subscription ID to validate

    Returns:
        True if valid

    Raises:
        ValidationError: If subscription ID is invalid
    """
    pattern = r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
    if not re.match(pattern, subscription_id):
        raise ValidationError(
            f"Invalid subscription ID format: {subscription_id}. "
            "Expected format: xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"
        )
    return True


def validate_resource_group_name(name: str) -> bool:
    """
    Validate Azure resource group name.

    Args:
        name: Resource group name

    Returns:
        True if valid

    Raises:
        ValidationError: If name is invalid
    """
    if not name:
        raise ValidationError("Resource group name cannot be empty")

    if len(name) > 90:
        raise ValidationError(f"Resource group name too long: {len(name)} chars (max 90)")

    # Can contain alphanumeric, underscore, parentheses, hyphen, period (except at end)
    pattern = r"^[\w\-\.\(\)]+$"
    if not re.match(pattern, name):
        raise ValidationError(
            f"Invalid resource group name: {name}. "
            "Must contain only alphanumeric, underscore, parentheses, hyphen, or period"
        )

    if name.endswith("."):
        raise ValidationError("Resource group name cannot end with a period")

    return True


def validate_vault_name(name: str) -> bool:
    """
    Validate Recovery Services or Backup vault name.

    Args:
        name: Vault name

    Returns:
        True if valid

    Raises:
        ValidationError: If name is invalid
    """
    if not name:
        raise ValidationError("Vault name cannot be empty")

    if len(name) < 2 or len(name) > 50:
        raise ValidationError(
            f"Vault name length {len(name)} invalid (must be 2-50 characters)"
        )

    # Must start with letter, contain only alphanumeric and hyphens
    pattern = r"^[a-zA-Z][a-zA-Z0-9\-]*$"
    if not re.match(pattern, name):
        raise ValidationError(
            f"Invalid vault name: {name}. "
            "Must start with a letter and contain only alphanumeric characters and hyphens"
        )

    return True


def validate_azure_resource_id(resource_id: str) -> bool:
    """
    Validate Azure resource ID format.

    Args:
        resource_id: Resource ID to validate

    Returns:
        True if valid

    Raises:
        ValidationError: If resource ID is invalid
    """
    if not resource_id:
        raise ValidationError("Resource ID cannot be empty")

    if not resource_id.startswith("/subscriptions/"):
        raise ValidationError(
            f"Invalid resource ID: {resource_id}. Must start with /subscriptions/"
        )

    # Basic structure validation
    parts = resource_id.split("/")
    if len(parts) < 9:  # Minimum: /subscriptions/{sub}/resourceGroups/{rg}/providers/{ns}/{type}/{name}
        raise ValidationError(
            f"Invalid resource ID structure: {resource_id}. Incomplete resource path"
        )

    return True


def parse_resource_id(resource_id: str) -> dict:
    """
    Parse Azure resource ID into components.

    Args:
        resource_id: Azure resource ID

    Returns:
        Dictionary with subscription_id, resource_group, provider, resource_type, resource_name
    """
    validate_azure_resource_id(resource_id)

    parts = resource_id.split("/")
    parsed = {
        "subscription_id": parts[2] if len(parts) > 2 else None,
        "resource_group": parts[4] if len(parts) > 4 else None,
        "provider": parts[6] if len(parts) > 6 else None,
        "resource_type": parts[7] if len(parts) > 7 else None,
        "resource_name": parts[8] if len(parts) > 8 else None,
    }

    return parsed


def validate_location(location: str) -> bool:
    """
    Validate Azure location/region name.

    Args:
        location: Azure region name

    Returns:
        True if valid

    Raises:
        ValidationError: If location is invalid
    """
    if not location:
        raise ValidationError("Location cannot be empty")

    # Location should be lowercase, alphanumeric only (no spaces or special chars)
    pattern = r"^[a-z0-9]+$"
    if not re.match(pattern, location):
        raise ValidationError(
            f"Invalid location: {location}. "
            "Must be lowercase alphanumeric (e.g., 'eastus', 'westeurope')"
        )

    return True


def validate_datetime_string(dt_string: str, allow_none: bool = True) -> Optional[datetime]:
    """
    Validate and parse datetime string in ISO 8601 format.

    Args:
        dt_string: Datetime string to validate
        allow_none: Whether None/empty string is acceptable

    Returns:
        Parsed datetime object or None

    Raises:
        ValidationError: If datetime string is invalid
    """
    if not dt_string:
        if allow_none:
            return None
        raise ValidationError("Datetime string cannot be empty")

    try:
        return datetime.fromisoformat(dt_string.replace("Z", "+00:00"))
    except ValueError as e:
        raise ValidationError(
            f"Invalid datetime format: {dt_string}. Expected ISO 8601 format (e.g., '2024-01-15T10:30:00Z'). Error: {e}"
        )
