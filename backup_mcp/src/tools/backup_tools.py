"""MCP tools for backup operations."""

from typing import Optional
from mcp.server import Server
from src.azure_clients.backup_client import AzureBackupClient
from src.azure_clients.vault_client import AzureVaultClient
from src.azure_clients.resource_client import AzureResourceClient
from src.azure_clients.rbac_client import AzureRBACClient
from src.config import settings
from src.utils.consent_manager import (
    create_combined_proposal,
    ResourceSpec,
    RoleSpec,
    ConsentActionType,
)
from src.utils.validators import ValidationError, parse_resource_id
from src.utils.resource_checker import validate_disk_backup_prerequisites
import structlog

logger = structlog.get_logger(__name__)

mcp_server: Optional[Server] = None


def register_backup_tools(server: Server):
    """Register backup operation tools with the MCP server."""
    global mcp_server
    mcp_server = server

    @server.call_tool()
    async def list_protected_vms(
        subscription_id: str,
        vault_name: str,
        resource_group: str,
    ) -> list[dict]:
        """
        List protected VMs in a Recovery Services vault.

        Args:
            subscription_id: Azure subscription ID
            vault_name: Vault name
            resource_group: Resource group name

        Returns:
            List of protected VM details
        """
        try:
            backup_client = AzureBackupClient(subscription_id)
            return await backup_client.list_protected_items(
                resource_group,
                vault_name,
                vault_type="recovery_services",
                filter_query="backupManagementType eq 'AzureIaasVM'",
            )

        except Exception as e:
            logger.error(f"Error listing protected VMs: {e}")
            return {"error": str(e), "error_type": "azure_error"}

    @server.call_tool()
    async def list_protected_disks(
        subscription_id: str,
        vault_name: str,
        resource_group: str,
    ) -> list[dict]:
        """
        List protected disks in a Backup vault.

        Args:
            subscription_id: Azure subscription ID
            vault_name: Vault name
            resource_group: Resource group name

        Returns:
            List of protected disk details
        """
        try:
            backup_client = AzureBackupClient(subscription_id)
            return await backup_client.list_protected_items(
                resource_group,
                vault_name,
                vault_type="backup",
            )

        except Exception as e:
            logger.error(f"Error listing protected disks: {e}")
            return {"error": str(e), "error_type": "azure_error"}

    @server.call_tool()
    async def enable_vm_backup(
        subscription_id: str,
        vault_name: str,
        vault_resource_group: str,
        vm_resource_id: str,
        policy_name: str,
    ) -> dict:
        """
        Enable backup protection for an Azure VM.
        
        Note: VM backup with Recovery Services Vault does NOT require explicit RBAC
        role assignments. Azure handles permissions internally for VM backup operations.
        This is different from Disk backup which requires explicit RBAC roles.

        Args:
            subscription_id: Azure subscription ID
            vault_name: Vault name
            vault_resource_group: Vault resource group name
            vm_resource_id: VM resource ID
            policy_name: Backup policy name

        Returns:
            Operation status with job information
        """
        try:
            backup_client = AzureBackupClient(subscription_id)

            # Construct policy ID
            policy_id = f"/subscriptions/{subscription_id}/resourceGroups/{vault_resource_group}/providers/Microsoft.RecoveryServices/vaults/{vault_name}/backupPolicies/{policy_name}"

            result = await backup_client.enable_vm_backup(
                vault_resource_group,
                vault_name,
                vm_resource_id,
                policy_id,
            )

            return result

        except ValidationError as e:
            return {"error": str(e), "error_type": "validation_error"}
        except Exception as e:
            logger.error(f"Error enabling VM backup: {e}")
            return {"error": str(e), "error_type": "azure_error"}

    @server.call_tool()
    async def enable_disk_backup(
        subscription_id: str,
        vault_name: str,
        vault_resource_group: str,
        disk_resource_id: str,
        policy_name: str,
        snapshot_resource_group_name: str,
        auto_create_snapshot_rg: bool = True,
        auto_assign_roles: bool = True,
    ) -> dict:
        """
        Enable backup protection for an Azure Disk with prerequisite checks.
        
        IMPORTANT: Disk backup REQUIRES explicit RBAC role assignments:
        1. "Disk Backup Reader" role on the disk resource
        2. "Disk Snapshot Contributor" role on the snapshot resource group
        
        These roles allow the Backup Vault's managed identity to read the disk
        and create snapshots. Set auto_assign_roles=True to handle this automatically.

        Args:
            subscription_id: Azure subscription ID
            vault_name: Vault name
            vault_resource_group: Vault resource group name
            disk_resource_id: Disk resource ID
            policy_name: Backup policy name
            snapshot_resource_group_name: Resource group name for snapshots
            auto_create_snapshot_rg: Create snapshot RG if missing
            auto_assign_roles: Automatically assign required roles

        Returns:
            Operation status, job information, or consent proposal
        """
        try:
            disk_parsed = parse_resource_id(disk_resource_id)

            # Get vault identity
            vault_client = AzureVaultClient(subscription_id)
            principal_id = await vault_client.get_vault_identity(
                vault_resource_group,
                vault_name,
                vault_type="backup",
            )

            if not principal_id:
                return {
                    "error": f"Vault '{vault_name}' does not have managed identity enabled",
                    "error_type": "prerequisite_error",
                    "recommendation": "Enable system-assigned managed identity on the vault",
                }

            # Check prerequisites
            resource_client = AzureResourceClient(subscription_id)
            rbac_client = AzureRBACClient(subscription_id)

            validation = await validate_disk_backup_prerequisites(
                resource_client,
                rbac_client,
                subscription_id,
                disk_resource_id,
                snapshot_resource_group_name,
                principal_id,
            )

            # Build consent proposal if needed
            resources_to_create = []
            roles_to_assign = []

            if validation["snapshot_rg_needs_creation"]:
                if not auto_create_snapshot_rg:
                    return {
                        "error": f"Snapshot resource group '{snapshot_resource_group_name}' does not exist",
                        "error_type": "resource_not_found",
                    }

                resources_to_create.append(
                    ResourceSpec(
                        resource_type="Resource Group",
                        name=snapshot_resource_group_name,
                        location=disk_parsed.get("location", ""),
                        subscription_id=subscription_id,
                    )
                )

            if validation["missing_roles"]:
                if not auto_assign_roles:
                    return {
                        "error": "Missing required role assignments",
                        "missing_roles": [
                            {"role": r.role_name, "scope": r.scope}
                            for r in validation["missing_roles"]
                        ],
                        "error_type": "authorization_error",
                    }

                for role_check in validation["missing_roles"]:
                    roles_to_assign.append(
                        RoleSpec(
                            role_name=role_check.role_name,
                            scope=role_check.scope,
                            principal_id=principal_id,
                            principal_type="ServicePrincipal",
                        )
                    )

            # Generate consent if resources or roles needed
            if resources_to_create or roles_to_assign:
                consent = create_combined_proposal(
                    action_type=ConsentActionType.ENABLE_BACKUP,
                    description=f"Enable disk backup for '{disk_parsed['resource_name']}' with required resources and permissions",
                    resources=resources_to_create,
                    roles=roles_to_assign,
                    warnings=[
                        "Disk Backup Reader role will be assigned at disk resource level (least privilege)",
                        "Disk Snapshot Contributor role will be assigned at snapshot resource group level",
                    ],
                )

                return {
                    "requires_consent": True,
                    "consent_proposal": consent,
                    "message": "Prerequisite resources and roles need to be created/assigned. Please review and approve.",
                }

            # Prerequisites met, enable backup
            snapshot_rg_id = f"/subscriptions/{subscription_id}/resourceGroups/{snapshot_resource_group_name}"
            policy_id = f"/subscriptions/{subscription_id}/resourceGroups/{vault_resource_group}/providers/Microsoft.DataProtection/backupVaults/{vault_name}/backupPolicies/{policy_name}"

            backup_client = AzureBackupClient(subscription_id)
            result = await backup_client.enable_disk_backup(
                vault_resource_group,
                vault_name,
                disk_resource_id,
                policy_id,
                snapshot_rg_id,
            )

            return result

        except ValidationError as e:
            return {"error": str(e), "error_type": "validation_error"}
        except Exception as e:
            logger.error(f"Error enabling disk backup: {e}")
            return {"error": str(e), "error_type": "azure_error"}

    @server.call_tool()
    async def trigger_vm_backup(
        subscription_id: str,
        vault_name: str,
        resource_group: str,
        protected_item_name: str,
        retention_days: int = 30,
    ) -> dict:
        """
        Trigger an on-demand backup for a protected VM.

        Args:
            subscription_id: Azure subscription ID
            vault_name: Vault name
            resource_group: Resource group name
            protected_item_name: Protected item name
            retention_days: Retention period in days

        Returns:
            Job information
        """
        try:
            backup_client = AzureBackupClient(subscription_id)
            return await backup_client.trigger_backup(
                resource_group,
                vault_name,
                "recovery_services",
                protected_item_name,
                retention_days,
            )

        except Exception as e:
            logger.error(f"Error triggering VM backup: {e}")
            return {"error": str(e), "error_type": "azure_error"}

    @server.call_tool()
    async def trigger_disk_backup(
        subscription_id: str,
        vault_name: str,
        resource_group: str,
        backup_instance_name: str,
    ) -> dict:
        """
        Trigger an on-demand backup for a protected disk.

        Args:
            subscription_id: Azure subscription ID
            vault_name: Vault name
            resource_group: Resource group name
            backup_instance_name: Backup instance name

        Returns:
            Job information
        """
        try:
            backup_client = AzureBackupClient(subscription_id)
            return await backup_client.trigger_backup(
                resource_group,
                vault_name,
                "backup",
                backup_instance_name,
            )

        except Exception as e:
            logger.error(f"Error triggering disk backup: {e}")
            return {"error": str(e), "error_type": "azure_error"}

    @server.call_tool()
    async def create_vm_backup_policy(
        subscription_id: str,
        vault_name: str,
        resource_group: str,
        policy_name: str,
        schedule_time: str = "02:00",
        retention_daily_count: int = 30,
        retention_weekly_count: int = 12,
    ) -> dict:
        """
        Create a backup policy for Azure VMs.

        Args:
            subscription_id: Azure subscription ID
            vault_name: Vault name
            resource_group: Resource group name
            policy_name: Policy name
            schedule_time: Backup time in HH:MM format
            retention_daily_count: Daily retention count
            retention_weekly_count: Weekly retention count

        Returns:
            Policy details
        """
        try:
            backup_client = AzureBackupClient(subscription_id)
            return await backup_client.create_vm_backup_policy(
                resource_group,
                vault_name,
                policy_name,
                schedule_time,
                "Daily",
                retention_daily_count,
                retention_weekly_count,
            )

        except Exception as e:
            logger.error(f"Error creating VM backup policy: {e}")
            return {"error": str(e), "error_type": "azure_error"}

    @server.call_tool()
    async def create_disk_backup_policy(
        subscription_id: str,
        vault_name: str,
        resource_group: str,
        policy_name: str,
        backup_frequency_hours: int = 4,
        retention_days: int = 7,
    ) -> dict:
        """
        Create a backup policy for Azure Disks.

        Args:
            subscription_id: Azure subscription ID
            vault_name: Vault name
            resource_group: Resource group name
            policy_name: Policy name
            backup_frequency_hours: Backup frequency in hours
            retention_days: Retention period in days

        Returns:
            Policy details
        """
        try:
            backup_client = AzureBackupClient(subscription_id)
            return await backup_client.create_disk_backup_policy(
                resource_group,
                vault_name,
                policy_name,
                backup_frequency_hours,
                retention_days,
            )

        except Exception as e:
            logger.error(f"Error creating disk backup policy: {e}")
            return {"error": str(e), "error_type": "azure_error"}

    logger.info("Backup operation tools registered")
