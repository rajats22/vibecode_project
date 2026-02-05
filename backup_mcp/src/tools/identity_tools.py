"""MCP tools for identity and RBAC operations."""

from typing import Optional
from mcp.server import Server
from src.azure_clients.rbac_client import AzureRBACClient
from src.azure_clients.vault_client import AzureVaultClient
import structlog

logger = structlog.get_logger(__name__)

mcp_server: Optional[Server] = None


def register_identity_tools(server: Server):
    """Register identity and RBAC tools with the MCP server."""
    global mcp_server
    mcp_server = server

    @server.call_tool()
    async def list_vault_role_assignments(
        subscription_id: str,
        vault_name: str,
        resource_group: str,
        vault_type: str = "recovery_services",
    ) -> list[dict]:
        """
        List role assignments for a vault's managed identity.

        Args:
            subscription_id: Azure subscription ID
            vault_name: Vault name
            resource_group: Resource group name
            vault_type: Type of vault

        Returns:
            List of role assignments
        """
        try:
            # Get vault identity
            vault_client = AzureVaultClient(subscription_id)
            principal_id = await vault_client.get_vault_identity(
                resource_group,
                vault_name,
                vault_type,
            )

            if not principal_id:
                return {
                    "error": "Vault does not have managed identity enabled",
                    "error_type": "identity_not_found",
                }

            # List role assignments
            rbac_client = AzureRBACClient(subscription_id)
            scope = f"/subscriptions/{subscription_id}"

            return await rbac_client.list_role_assignments(scope, principal_id)

        except Exception as e:
            logger.error(f"Error listing vault role assignments: {e}")
            return {"error": str(e), "error_type": "azure_error"}

    @server.call_tool()
    async def assign_role_to_vault(
        subscription_id: str,
        vault_name: str,
        vault_resource_group: str,
        vault_type: str,
        target_scope: str,
        role_name: str,
    ) -> dict:
        """
        Assign a role to the vault's managed identity.

        Args:
            subscription_id: Azure subscription ID
            vault_name: Vault name
            vault_resource_group: Vault resource group
            vault_type: Type of vault
            target_scope: Scope for the role assignment (resource ID)
            role_name: Role name (e.g., "Disk Backup Reader")

        Returns:
            Role assignment details
        """
        try:
            # Get vault identity
            vault_client = AzureVaultClient(subscription_id)
            principal_id = await vault_client.get_vault_identity(
                vault_resource_group,
                vault_name,
                vault_type,
            )

            if not principal_id:
                return {
                    "error": "Vault does not have managed identity enabled",
                    "error_type": "identity_not_found",
                }

            # Create role assignment
            rbac_client = AzureRBACClient(subscription_id)
            result = await rbac_client.create_role_assignment(
                target_scope,
                principal_id,
                role_name,
                "ServicePrincipal",
            )

            return result

        except Exception as e:
            logger.error(f"Error assigning role to vault: {e}")
            return {"error": str(e), "error_type": "azure_error"}

    logger.info("Identity tools registered")
