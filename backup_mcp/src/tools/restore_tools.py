"""MCP tools for restore operations."""

from typing import Optional
from mcp.server import Server
from src.azure_clients.restore_client import AzureRestoreClient
from src.azure_clients.resource_client import AzureResourceClient
from src.utils.consent_manager import create_resource_creation_proposal, ResourceSpec, ConsentActionType
from src.utils.validators import parse_resource_id
import structlog

logger = structlog.get_logger(__name__)

mcp_server: Optional[Server] = None


def register_restore_tools(server: Server):
    """Register restore operation tools with the MCP server."""
    global mcp_server
    mcp_server = server

    @server.call_tool()
    async def list_recovery_points(
        subscription_id: str,
        vault_name: str,
        resource_group: str,
        protected_item_name: str,
        vault_type: str = "recovery_services",
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> list[dict]:
        """
        List recovery points for a protected item.

        Args:
            subscription_id: Azure subscription ID
            vault_name: Vault name
            resource_group: Resource group name
            protected_item_name: Protected item or backup instance name
            vault_type: Type of vault
            start_date: Start date filter (ISO 8601)
            end_date: End date filter (ISO 8601)

        Returns:
            List of recovery points
        """
        try:
            restore_client = AzureRestoreClient(subscription_id)
            return await restore_client.list_recovery_points(
                resource_group,
                vault_name,
                protected_item_name,
                vault_type,
                start_date,
                end_date,
            )

        except Exception as e:
            logger.error(f"Error listing recovery points: {e}")
            return {"error": str(e), "error_type": "azure_error"}

    @server.call_tool()
    async def restore_vm(
        subscription_id: str,
        vault_name: str,
        vault_resource_group: str,
        protected_item_name: str,
        recovery_point_id: str,
        target_subscription_id: str,
        target_resource_group: str,
        target_storage_account_id: str,
        target_location: str,
        create_rg_if_missing: bool = True,
        restore_type: str = "RestoreDisks",
    ) -> dict:
        """
        Restore an Azure VM from a recovery point.

        Args:
            subscription_id: Vault subscription ID
            vault_name: Vault name
            vault_resource_group: Vault resource group
            protected_item_name: Protected item name
            recovery_point_id: Recovery point ID
            target_subscription_id: Target subscription for restore
            target_resource_group: Target resource group
            target_storage_account_id: Storage account for restore
            target_location: Target location
            create_rg_if_missing: Create target RG if missing
            restore_type: Restore type (RestoreDisks, AlternateLocation)

        Returns:
            Restore operation status or consent proposal
        """
        try:
            resource_client = AzureResourceClient(target_subscription_id)
            rg_exists = await resource_client.check_resource_group_exists(target_resource_group)

            if not rg_exists:
                if not create_rg_if_missing:
                    return {
                        "error": f"Target resource group '{target_resource_group}' does not exist",
                        "error_type": "resource_not_found",
                    }

                # Generate consent proposal
                resources = [
                    ResourceSpec(
                        resource_type="Resource Group",
                        name=target_resource_group,
                        location=target_location,
                        subscription_id=target_subscription_id,
                    )
                ]

                consent = create_resource_creation_proposal(
                    action_type=ConsentActionType.TRIGGER_RESTORE,
                    description=f"Restore VM to new resource group '{target_resource_group}'",
                    resources=resources,
                    warnings=[
                        "Cross-subscription restore requires appropriate permissions",
                        "Ensure vault managed identity has access to target subscription",
                    ] if subscription_id != target_subscription_id else [],
                )

                return {
                    "requires_consent": True,
                    "consent_proposal": consent,
                    "message": "Target resource group does not exist. Please review and approve.",
                }

            # Proceed with restore
            restore_client = AzureRestoreClient(subscription_id)
            target_rg_id = f"/subscriptions/{target_subscription_id}/resourceGroups/{target_resource_group}"

            result = await restore_client.trigger_vm_restore(
                vault_resource_group,
                vault_name,
                protected_item_name,
                recovery_point_id,
                target_rg_id,
                target_storage_account_id,
                restore_type,
                target_location,
            )

            return result

        except Exception as e:
            logger.error(f"Error restoring VM: {e}")
            return {"error": str(e), "error_type": "azure_error"}

    @server.call_tool()
    async def restore_disk(
        subscription_id: str,
        vault_name: str,
        vault_resource_group: str,
        backup_instance_name: str,
        recovery_point_id: str,
        target_disk_resource_id: str,
        create_rg_if_missing: bool = True,
    ) -> dict:
        """
        Restore an Azure Disk from a recovery point.

        Args:
            subscription_id: Vault subscription ID
            vault_name: Vault name
            vault_resource_group: Vault resource group
            backup_instance_name: Backup instance name
            recovery_point_id: Recovery point ID
            target_disk_resource_id: Target disk resource ID
            create_rg_if_missing: Create target RG if missing

        Returns:
            Restore operation status or consent proposal
        """
        try:
            disk_parsed = parse_resource_id(target_disk_resource_id)
            target_rg = disk_parsed["resource_group"]
            target_sub = disk_parsed["subscription_id"]

            resource_client = AzureResourceClient(target_sub)
            rg_exists = await resource_client.check_resource_group_exists(target_rg)

            if not rg_exists:
                if not create_rg_if_missing:
                    return {
                        "error": f"Target resource group '{target_rg}' does not exist",
                        "error_type": "resource_not_found",
                    }

                # Generate consent proposal
                resources = [
                    ResourceSpec(
                        resource_type="Resource Group",
                        name=target_rg,
                        location=disk_parsed.get("location", ""),
                        subscription_id=target_sub,
                    )
                ]

                consent = create_resource_creation_proposal(
                    action_type=ConsentActionType.TRIGGER_RESTORE,
                    description=f"Restore disk to new resource group '{target_rg}'",
                    resources=resources,
                )

                return {
                    "requires_consent": True,
                    "consent_proposal": consent,
                    "message": "Target resource group does not exist. Please review and approve.",
                }

            # Proceed with restore
            restore_client = AzureRestoreClient(subscription_id)
            result = await restore_client.trigger_disk_restore(
                vault_resource_group,
                vault_name,
                backup_instance_name,
                recovery_point_id,
                target_disk_resource_id,
            )

            return result

        except Exception as e:
            logger.error(f"Error restoring disk: {e}")
            return {"error": str(e), "error_type": "azure_error"}

    logger.info("Restore tools registered")
