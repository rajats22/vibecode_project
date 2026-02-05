"""Consent management for resource creation and modifications."""

from typing import Optional, Any
from dataclasses import dataclass, field
from enum import Enum
import json
from src.config import settings


class ConsentActionType(str, Enum):
    """Types of actions requiring consent."""

    CREATE_RESOURCE_GROUP = "create_resource_group"
    CREATE_VAULT = "create_vault"
    ENABLE_BACKUP = "enable_backup"
    ASSIGN_ROLE = "assign_role"
    CREATE_PRIVATE_ENDPOINT = "create_private_endpoint"
    CREATE_DNS_ZONE = "create_dns_zone"
    TRIGGER_RESTORE = "trigger_restore"
    MODIFY_VAULT_SECURITY = "modify_vault_security"
    FIX_ERROR = "fix_error"


@dataclass
class ResourceSpec:
    """Specification for a resource to be created."""

    resource_type: str
    name: str
    location: Optional[str] = None
    resource_group: Optional[str] = None
    subscription_id: Optional[str] = None
    properties: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "resource_type": self.resource_type,
            "name": self.name,
            "location": self.location,
            "resource_group": self.resource_group,
            "subscription_id": self.subscription_id,
            "properties": self.properties,
        }


@dataclass
class RoleSpec:
    """Specification for a role assignment."""

    role_name: str
    scope: str
    principal_id: str
    principal_type: str = "ServicePrincipal"

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "role_name": self.role_name,
            "scope": self.scope,
            "principal_id": self.principal_id,
            "principal_type": self.principal_type,
        }


@dataclass
class ConsentProposal:
    """Consent proposal for actions requiring user approval."""

    action_type: ConsentActionType
    description: str
    resources_to_create: list[ResourceSpec] = field(default_factory=list)
    roles_to_assign: list[RoleSpec] = field(default_factory=list)
    estimated_cost: Optional[str] = None
    estimated_time: Optional[str] = None
    warnings: list[str] = field(default_factory=list)
    requires_approval: bool = True

    def total_resource_count(self) -> int:
        """Get total count of resources and roles."""
        return len(self.resources_to_create) + len(self.roles_to_assign)


def format_consent_proposal(proposal: ConsentProposal) -> str | dict:
    """
    Format consent proposal based on resource count.

    Returns formatted text for <5 resources, JSON for >=5 resources.

    Args:
        proposal: Consent proposal to format

    Returns:
        Formatted string or JSON dictionary
    """
    total_count = proposal.total_resource_count()

    # Return JSON format for >= threshold resources
    if total_count >= settings.consent_json_threshold:
        return {
            "requires_approval": proposal.requires_approval,
            "action_type": proposal.action_type.value,
            "description": proposal.description,
            "resources_to_create": [r.to_dict() for r in proposal.resources_to_create],
            "roles_to_assign": [r.to_dict() for r in proposal.roles_to_assign],
            "estimated_cost": proposal.estimated_cost,
            "estimated_time": proposal.estimated_time,
            "warnings": proposal.warnings,
            "total_count": total_count,
            "instructions": "This operation requires approval. Please review the changes and proceed with the operation after confirmation.",
        }

    # Return formatted text for < threshold resources
    lines = []
    lines.append(f"**Action Required**: {proposal.description}")
    lines.append("")

    if proposal.resources_to_create:
        lines.append("**Resources to Create:**")
        for resource in proposal.resources_to_create:
            location_str = f" in {resource.location}" if resource.location else ""
            rg_str = f" (Resource Group: {resource.resource_group})" if resource.resource_group else ""
            lines.append(f"- {resource.resource_type}: {resource.name}{location_str}{rg_str}")
        lines.append("")

    if proposal.roles_to_assign:
        lines.append("**Roles to Assign:**")
        for role in proposal.roles_to_assign:
            lines.append(f"- {role.role_name} on {role.scope}")
        lines.append("")

    if proposal.estimated_cost:
        lines.append(f"**Estimated Cost:** {proposal.estimated_cost}")

    if proposal.estimated_time:
        lines.append(f"**Estimated Time:** {proposal.estimated_time}")

    if proposal.warnings:
        lines.append("")
        lines.append("**Warnings:**")
        for warning in proposal.warnings:
            lines.append(f"⚠️  {warning}")

    lines.append("")
    lines.append("**Do you approve this operation?**")
    lines.append("Please confirm to proceed with the above changes.")

    return "\n".join(lines)


def create_resource_creation_proposal(
    action_type: ConsentActionType,
    description: str,
    resources: list[ResourceSpec],
    warnings: Optional[list[str]] = None,
) -> str | dict:
    """
    Create a consent proposal for resource creation.

    Args:
        action_type: Type of action
        description: Human-readable description
        resources: Resources to create
        warnings: Optional warnings

    Returns:
        Formatted consent proposal
    """
    proposal = ConsentProposal(
        action_type=action_type,
        description=description,
        resources_to_create=resources,
        warnings=warnings or [],
    )
    return format_consent_proposal(proposal)


def create_role_assignment_proposal(
    description: str,
    roles: list[RoleSpec],
    warnings: Optional[list[str]] = None,
) -> str | dict:
    """
    Create a consent proposal for role assignments.

    Args:
        description: Human-readable description
        roles: Roles to assign
        warnings: Optional warnings

    Returns:
        Formatted consent proposal
    """
    proposal = ConsentProposal(
        action_type=ConsentActionType.ASSIGN_ROLE,
        description=description,
        roles_to_assign=roles,
        warnings=warnings or [],
    )
    return format_consent_proposal(proposal)


def create_combined_proposal(
    action_type: ConsentActionType,
    description: str,
    resources: list[ResourceSpec],
    roles: list[RoleSpec],
    estimated_cost: Optional[str] = None,
    estimated_time: Optional[str] = None,
    warnings: Optional[list[str]] = None,
) -> str | dict:
    """
    Create a consent proposal combining resource creation and role assignments.

    Args:
        action_type: Type of action
        description: Human-readable description
        resources: Resources to create
        roles: Roles to assign
        estimated_cost: Optional cost estimate
        estimated_time: Optional time estimate
        warnings: Optional warnings

    Returns:
        Formatted consent proposal
    """
    proposal = ConsentProposal(
        action_type=action_type,
        description=description,
        resources_to_create=resources,
        roles_to_assign=roles,
        estimated_cost=estimated_cost,
        estimated_time=estimated_time,
        warnings=warnings or [],
    )
    return format_consent_proposal(proposal)
