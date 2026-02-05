"""Resource checking and validation utilities."""

from typing import Optional, Dict, Any
from dataclasses import dataclass
import structlog

logger = structlog.get_logger(__name__)


@dataclass
class ResourceGroupCheck:
    """Result of resource group existence check."""

    exists: bool
    name: str
    location: Optional[str] = None
    subscription_id: Optional[str] = None


@dataclass
class RoleAssignmentCheck:
    """Result of role assignment check."""

    role_name: str
    scope: str
    is_assigned: bool
    assignment_id: Optional[str] = None


@dataclass
class VaultRoleStatus:
    """Status of vault identity role assignments."""

    vault_name: str
    principal_id: str
    missing_roles: list[RoleAssignmentCheck]
    existing_roles: list[RoleAssignmentCheck]


async def check_resource_group_exists(
    resource_client: Any, subscription_id: str, resource_group_name: str
) -> ResourceGroupCheck:
    """
    Check if a resource group exists.

    Args:
        resource_client: Azure ResourceManagementClient instance
        subscription_id: Azure subscription ID
        resource_group_name: Resource group name

    Returns:
        ResourceGroupCheck with existence status
    """
    try:
        rg = resource_client.resource_groups.get(resource_group_name)
        return ResourceGroupCheck(
            exists=True,
            name=resource_group_name,
            location=rg.location,
            subscription_id=subscription_id,
        )
    except Exception as e:
        # ResourceNotFoundError indicates RG doesn't exist
        logger.debug(f"Resource group {resource_group_name} not found: {e}")
        return ResourceGroupCheck(
            exists=False,
            name=resource_group_name,
            subscription_id=subscription_id,
        )


async def check_vault_identity_roles(
    rbac_client: Any,
    subscription_id: str,
    principal_id: str,
    required_roles: Dict[str, str],
) -> list[RoleAssignmentCheck]:
    """
    Check which required roles are missing for a vault's managed identity.

    Args:
        rbac_client: Azure AuthorizationManagementClient instance
        subscription_id: Azure subscription ID
        principal_id: Managed identity principal ID
        required_roles: Dict mapping scope to role name

    Returns:
        List of RoleAssignmentCheck for missing roles
    """
    missing_roles = []

    for scope, role_name in required_roles.items():
        try:
            # List role assignments at the scope for this principal
            assignments = rbac_client.role_assignments.list_for_scope(
                scope=scope,
                filter=f"principalId eq '{principal_id}'",
            )

            # Check if the required role is assigned
            role_assigned = False
            for assignment in assignments:
                # Get role definition to check role name
                role_def = rbac_client.role_definitions.get_by_id(
                    assignment.role_definition_id
                )
                if role_def.role_name == role_name:
                    role_assigned = True
                    break

            if not role_assigned:
                missing_roles.append(
                    RoleAssignmentCheck(
                        role_name=role_name,
                        scope=scope,
                        is_assigned=False,
                    )
                )

        except Exception as e:
            logger.error(f"Error checking role assignment for {role_name} at {scope}: {e}")
            # Assume role is missing if we can't check
            missing_roles.append(
                RoleAssignmentCheck(
                    role_name=role_name,
                    scope=scope,
                    is_assigned=False,
                )
            )

    return missing_roles


async def validate_disk_backup_prerequisites(
    resource_client: Any,
    rbac_client: Any,
    subscription_id: str,
    disk_resource_id: str,
    snapshot_resource_group_name: str,
    vault_principal_id: str,
) -> Dict[str, Any]:
    """
    Validate prerequisites for enabling disk backup.

    Args:
        resource_client: Azure ResourceManagementClient
        rbac_client: Azure AuthorizationManagementClient
        subscription_id: Subscription ID
        disk_resource_id: Disk resource ID
        snapshot_resource_group_name: Snapshot resource group name
        vault_principal_id: Vault managed identity principal ID

    Returns:
        Dictionary with validation results and required actions
    """
    results = {
        "snapshot_rg_exists": False,
        "snapshot_rg_needs_creation": False,
        "missing_roles": [],
        "validation_passed": False,
    }

    # Check if snapshot resource group exists
    rg_check = await check_resource_group_exists(
        resource_client, subscription_id, snapshot_resource_group_name
    )
    results["snapshot_rg_exists"] = rg_check.exists
    results["snapshot_rg_needs_creation"] = not rg_check.exists

    # Check required role assignments
    snapshot_rg_scope = f"/subscriptions/{subscription_id}/resourceGroups/{snapshot_resource_group_name}"
    required_roles = {
        disk_resource_id: "Disk Backup Reader",
        snapshot_rg_scope: "Disk Snapshot Contributor",
    }

    missing_roles = await check_vault_identity_roles(
        rbac_client, subscription_id, vault_principal_id, required_roles
    )
    results["missing_roles"] = missing_roles

    # Validation passes if snapshot RG exists/will be created and no missing roles
    results["validation_passed"] = len(missing_roles) == 0

    return results


async def validate_vm_backup_prerequisites(
    rbac_client: Any,
    subscription_id: str,
    vm_resource_id: str,
    vault_principal_id: str,
) -> Dict[str, Any]:
    """
    Validate prerequisites for enabling VM backup.

    Args:
        rbac_client: Azure AuthorizationManagementClient
        subscription_id: Subscription ID
        vm_resource_id: VM resource ID
        vault_principal_id: Vault managed identity principal ID

    Returns:
        Dictionary with validation results
    """
    results = {
        "missing_roles": [],
        "validation_passed": False,
    }

    # For VM backup, vault identity needs Virtual Machine Contributor on VM or its resource group
    # Check at resource group level for easier management
    from src.utils.validators import parse_resource_id

    parsed = parse_resource_id(vm_resource_id)
    rg_scope = f"/subscriptions/{parsed['subscription_id']}/resourceGroups/{parsed['resource_group']}"

    required_roles = {
        rg_scope: "Virtual Machine Contributor",
    }

    missing_roles = await check_vault_identity_roles(
        rbac_client, subscription_id, vault_principal_id, required_roles
    )
    results["missing_roles"] = missing_roles
    results["validation_passed"] = len(missing_roles) == 0

    return results
