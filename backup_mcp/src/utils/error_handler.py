"""Error handling and fix proposal generation."""

from typing import Optional, Dict, Any
from dataclasses import dataclass
import structlog

logger = structlog.get_logger(__name__)


@dataclass
class ErrorInfo:
    """Information about an Azure error."""

    code: str
    message: str
    recommendations: list[str]
    details: Optional[Dict[str, Any]] = None


@dataclass
class FixProposal:
    """Proposal for fixing an error."""

    error_code: str
    error_message: str
    fix_description: str
    fix_actions: list[str]
    requires_approval: bool = True
    automated_fix_available: bool = False
    parameters: Optional[Dict[str, Any]] = None


def parse_azure_error(error: Exception) -> ErrorInfo:
    """
    Parse Azure error response and extract error information.

    Args:
        error: Azure exception

    Returns:
        ErrorInfo object with parsed error details
    """
    # Extract error details from Azure SDK exceptions
    error_code = "UnknownError"
    error_message = str(error)
    recommendations = []
    details = {}

    # Try to extract structured error info from Azure exceptions
    if hasattr(error, "error"):
        error_obj = error.error
        if hasattr(error_obj, "code"):
            error_code = error_obj.code
        if hasattr(error_obj, "message"):
            error_message = error_obj.message
        if hasattr(error_obj, "details") and error_obj.details:
            for detail in error_obj.details:
                if hasattr(detail, "message"):
                    recommendations.append(detail.message)
    elif hasattr(error, "message"):
        error_message = error.message

    # Try to extract recommendations from error response
    if hasattr(error, "response") and error.response:
        try:
            import json
            response_data = error.response.json() if hasattr(error.response, "json") else {}
            if "error" in response_data:
                error_data = response_data["error"]
                if "recommendations" in error_data:
                    recommendations.extend(error_data["recommendations"])
                if "details" in error_data:
                    details = error_data["details"]
        except Exception:
            pass

    return ErrorInfo(
        code=error_code,
        message=error_message,
        recommendations=recommendations,
        details=details,
    )


def generate_fix_proposal(error_info: ErrorInfo) -> Optional[FixProposal]:
    """
    Generate a fix proposal based on error information.

    Args:
        error_info: Parsed error information

    Returns:
        FixProposal if a fix is available, None otherwise
    """
    error_code = error_info.code
    error_message = error_info.message

    # VM not running error
    if "UserErrorVmNotRunning" in error_code or "VM is not running" in error_message:
        return FixProposal(
            error_code=error_code,
            error_message=error_message,
            fix_description="The virtual machine must be running for backup operations",
            fix_actions=[
                "Start the virtual machine",
                "Wait for VM to be in 'Running' state",
                "Retry the backup operation",
            ],
            requires_approval=True,
            automated_fix_available=False,  # Requires external action
        )

    # Storage quota error
    if "UserErrorBCMPremiumStorageQuotaError" in error_code or "quota" in error_message.lower():
        return FixProposal(
            error_code=error_code,
            error_message=error_message,
            fix_description="Storage account quota exceeded",
            fix_actions=[
                "Increase storage account quota in Azure portal",
                "Or select a different storage account with available capacity",
                "Or clean up old recovery points to free space",
            ],
            requires_approval=True,
            automated_fix_available=False,
        )

    # Policy restriction error
    if "UserErrorRequestDisallowedByPolicy" in error_code or "policy" in error_message.lower():
        return FixProposal(
            error_code=error_code,
            error_message=error_message,
            fix_description="Operation blocked by Azure Policy",
            fix_actions=[
                "Review Azure Policy assignments on the subscription/resource group",
                "Modify policy to allow this operation",
                "Or request exemption from policy",
            ],
            requires_approval=True,
            automated_fix_available=False,
        )

    # Immutability locked error
    if "BMSUserErrorObjectLocked" in error_code or "immutability" in error_message.lower():
        return FixProposal(
            error_code=error_code,
            error_message=error_message,
            fix_description="Vault has immutability enabled in locked state",
            fix_actions=[
                "Immutability in 'Locked' state cannot be disabled",
                "This is a permanent security feature",
                "Retention policies cannot be reduced for locked vaults",
            ],
            requires_approval=False,
            automated_fix_available=False,
        )

    # Vault in soft-deleted state
    if "UserErrorVaultInDeletionState" in error_code or "soft-deleted" in error_message.lower():
        return FixProposal(
            error_code=error_code,
            error_message=error_message,
            fix_description="Vault is in soft-deleted state",
            fix_actions=[
                "Restore the vault from soft-deleted state",
                "Or wait for retention period to expire",
                "Or use a different vault name/location",
            ],
            requires_approval=True,
            automated_fix_available=False,
        )

    # Missing role assignment error
    if "authorization" in error_message.lower() or "permission" in error_message.lower():
        return FixProposal(
            error_code=error_code,
            error_message=error_message,
            fix_description="Missing required role assignments or permissions",
            fix_actions=[
                "Check vault managed identity has required roles on target resources",
                "For disk backup: Disk Backup Reader on disk, Disk Snapshot Contributor on snapshot resource group",
                "For VM backup: Virtual Machine Contributor on VM resource group",
                "Use assign_role_to_vault tool to grant missing permissions",
            ],
            requires_approval=True,
            automated_fix_available=True,
            parameters={"action": "assign_roles"},
        )

    # Resource Guard / MUA error
    if "ResourceGuardProxyArmCallFailed" in error_code or "multi-user authorization" in error_message.lower():
        return FixProposal(
            error_code=error_code,
            error_message=error_message,
            fix_description="Multi-User Authorization (MUA) is enabled on this vault",
            fix_actions=[
                "MUA requires additional authorization from resource guard owner",
                "Contact the resource guard administrator",
                "Obtain authorization token from resource guard",
                "Retry operation with authorization token",
            ],
            requires_approval=False,
            automated_fix_available=False,
        )

    # Generic recommendation from Azure
    if error_info.recommendations:
        return FixProposal(
            error_code=error_code,
            error_message=error_message,
            fix_description="Azure provided the following recommendations",
            fix_actions=error_info.recommendations,
            requires_approval=True,
            automated_fix_available=False,
        )

    # No specific fix available
    logger.warning(f"No fix proposal available for error code: {error_code}")
    return None


def format_fix_proposal(proposal: FixProposal) -> str:
    """
    Format fix proposal as human-readable text.

    Args:
        proposal: Fix proposal to format

    Returns:
        Formatted string
    """
    lines = []
    lines.append(f"**Error**: {proposal.error_code}")
    lines.append(f"**Message**: {proposal.error_message}")
    lines.append("")
    lines.append(f"**Fix**: {proposal.fix_description}")
    lines.append("")
    lines.append("**Recommended Actions:**")
    for i, action in enumerate(proposal.fix_actions, 1):
        lines.append(f"{i}. {action}")

    if proposal.automated_fix_available:
        lines.append("")
        lines.append("✓ Automated fix available - approve to apply")
    elif proposal.requires_approval:
        lines.append("")
        lines.append("⚠️  Manual intervention required")

    return "\n".join(lines)
