"""MCP tools for vault management operations."""

from typing import Optional
from mcp.server import Server
from src.azure_clients.vault_client import AzureVaultClient
from src.azure_clients.resource_client import AzureResourceClient
from src.config import settings
from src.utils.consent_manager import (
    create_resource_creation_proposal,
    ResourceSpec,
    ConsentActionType,
)
from src.utils.validators import ValidationError
import structlog

logger = structlog.get_logger(__name__)

# This will be set by server.py
mcp_server: Optional[Server] = None


def register_vault_tools(server: Server):
    """Register vault management tools with the MCP server."""
    global mcp_server
    mcp_server = server

    @server.call_tool()
    async def list_recovery_services_vaults(
        subscription_ids: Optional[list[str]] = None,
        resource_group: Optional[str] = None,
    ) -> list[dict]:
        """
        List Recovery Services vaults across subscriptions.

        Args:
            subscription_ids: List of subscription IDs (uses all configured if not provided)
            resource_group: Optional filter by resource group

        Returns:
            List of vault details
        """
        try:
            subs = subscription_ids or settings.get_subscription_ids()
            logger.info(f"Listing Recovery Services vaults across {len(subs)} subscriptions")

            if len(subs) == 1:
                client = AzureVaultClient(subs[0])
                return await client.list_recovery_services_vaults(resource_group)
            else:
                # Multi-subscription query
                client = AzureVaultClient(subs[0])  # Use first for API calls
                return await client.list_vaults_multi_subscription(
                    subs, vault_type="recovery_services"
                )

        except ValidationError as e:
            return {"error": str(e), "error_type": "validation_error"}
        except Exception as e:
            logger.error(f"Error listing Recovery Services vaults: {e}")
            return {"error": str(e), "error_type": "azure_error"}

    @server.call_tool()
    async def list_backup_vaults(
        subscription_ids: Optional[list[str]] = None,
        resource_group: Optional[str] = None,
    ) -> list[dict]:
        """
        List Backup vaults (DataProtection) across subscriptions.

        Args:
            subscription_ids: List of subscription IDs (uses all configured if not provided)
            resource_group: Optional filter by resource group

        Returns:
            List of vault details
        """
        try:
            subs = subscription_ids or settings.get_subscription_ids()
            logger.info(f"Listing Backup vaults across {len(subs)} subscriptions")

            if len(subs) == 1:
                client = AzureVaultClient(subs[0])
                return await client.list_backup_vaults(resource_group)
            else:
                # Multi-subscription query
                client = AzureVaultClient(subs[0])
                return await client.list_vaults_multi_subscription(
                    subs, vault_type="backup"
                )

        except ValidationError as e:
            return {"error": str(e), "error_type": "validation_error"}
        except Exception as e:
            logger.error(f"Error listing Backup vaults: {e}")
            return {"error": str(e), "error_type": "azure_error"}

    @server.call_tool()
    async def create_recovery_services_vault(
        subscription_id: str,
        resource_group: str,
        vault_name: str,
        location: str,
        create_rg_if_missing: bool = True,
        sku: str = "Standard",
        enable_system_identity: bool = True,
        tags: Optional[dict] = None,
    ) -> dict:
        """
        Create a Recovery Services vault.

        Args:
            subscription_id: Azure subscription ID
            resource_group: Resource group name
            vault_name: Vault name
            location: Azure region
            create_rg_if_missing: Create resource group if it doesn't exist
            sku: Vault SKU (Standard or RS0)
            enable_system_identity: Enable system-assigned managed identity
            tags: Optional tags

        Returns:
            Vault details or consent proposal
        """
        try:
            resource_client = AzureResourceClient(subscription_id)

            # Check if resource group exists
            rg_exists = await resource_client.check_resource_group_exists(resource_group)

            if not rg_exists:
                if not create_rg_if_missing:
                    return {
                        "error": f"Resource group '{resource_group}' does not exist",
                        "error_type": "resource_not_found",
                    }

                # Generate consent proposal for RG creation
                resources = [
                    ResourceSpec(
                        resource_type="Resource Group",
                        name=resource_group,
                        location=location,
                        subscription_id=subscription_id,
                    ),
                    ResourceSpec(
                        resource_type="Recovery Services Vault",
                        name=vault_name,
                        location=location,
                        resource_group=resource_group,
                        subscription_id=subscription_id,
                        properties={"sku": sku, "identity": "SystemAssigned" if enable_system_identity else "None"},
                    ),
                ]

                consent = create_resource_creation_proposal(
                    action_type=ConsentActionType.CREATE_VAULT,
                    description=f"Create Recovery Services vault '{vault_name}' in new resource group '{resource_group}'",
                    resources=resources,
                )

                return {
                    "requires_consent": True,
                    "consent_proposal": consent,
                    "message": "Resource group does not exist. Please review and approve the proposed changes.",
                }

            # Resource group exists, proceed with vault creation
            vault_client = AzureVaultClient(subscription_id)
            result = await vault_client.create_recovery_services_vault(
                resource_group,
                vault_name,
                location,
                sku,
                enable_system_identity,
                tags,
            )

            logger.info(f"Recovery Services vault created: {vault_name}")
            return result

        except ValidationError as e:
            return {"error": str(e), "error_type": "validation_error"}
        except Exception as e:
            logger.error(f"Error creating Recovery Services vault: {e}")
            return {"error": str(e), "error_type": "azure_error"}

    @server.call_tool()
    async def create_backup_vault(
        subscription_id: str,
        resource_group: str,
        vault_name: str,
        location: str,
        create_rg_if_missing: bool = True,
        storage_redundancy: str = "LocallyRedundant",
        enable_system_identity: bool = True,
        tags: Optional[dict] = None,
    ) -> dict:
        """
        Create a Backup vault (DataProtection).

        Args:
            subscription_id: Azure subscription ID
            resource_group: Resource group name
            vault_name: Vault name
            location: Azure region
            create_rg_if_missing: Create resource group if it doesn't exist
            storage_redundancy: Storage redundancy (LocallyRedundant, GeoRedundant, ZoneRedundant)
            enable_system_identity: Enable system-assigned managed identity
            tags: Optional tags

        Returns:
            Vault details or consent proposal
        """
        try:
            resource_client = AzureResourceClient(subscription_id)

            # Check if resource group exists
            rg_exists = await resource_client.check_resource_group_exists(resource_group)

            if not rg_exists:
                if not create_rg_if_missing:
                    return {
                        "error": f"Resource group '{resource_group}' does not exist",
                        "error_type": "resource_not_found",
                    }

                # Generate consent proposal for RG creation
                resources = [
                    ResourceSpec(
                        resource_type="Resource Group",
                        name=resource_group,
                        location=location,
                        subscription_id=subscription_id,
                    ),
                    ResourceSpec(
                        resource_type="Backup Vault",
                        name=vault_name,
                        location=location,
                        resource_group=resource_group,
                        subscription_id=subscription_id,
                        properties={"storage_redundancy": storage_redundancy, "identity": "SystemAssigned" if enable_system_identity else "None"},
                    ),
                ]

                consent = create_resource_creation_proposal(
                    action_type=ConsentActionType.CREATE_VAULT,
                    description=f"Create Backup vault '{vault_name}' in new resource group '{resource_group}'",
                    resources=resources,
                )

                return {
                    "requires_consent": True,
                    "consent_proposal": consent,
                    "message": "Resource group does not exist. Please review and approve the proposed changes.",
                }

            # Resource group exists, proceed with vault creation
            vault_client = AzureVaultClient(subscription_id)
            result = await vault_client.create_backup_vault(
                resource_group,
                vault_name,
                location,
                storage_redundancy,
                enable_system_identity,
                tags,
            )

            logger.info(f"Backup vault created: {vault_name}")
            return result

        except ValidationError as e:
            return {"error": str(e), "error_type": "validation_error"}
        except Exception as e:
            logger.error(f"Error creating Backup vault: {e}")
            return {"error": str(e), "error_type": "azure_error"}

    @server.call_tool()
    async def get_vault_identity(
        subscription_id: str,
        resource_group: str,
        vault_name: str,
        vault_type: str = "recovery_services",
    ) -> dict:
        """
        Get the managed identity principal ID for a vault.

        Args:
            subscription_id: Azure subscription ID
            resource_group: Resource group name
            vault_name: Vault name
            vault_type: Type of vault ("recovery_services" or "backup")

        Returns:
            Identity details
        """
        try:
            vault_client = AzureVaultClient(subscription_id)
            principal_id = await vault_client.get_vault_identity(
                resource_group,
                vault_name,
                vault_type,
            )

            if principal_id:
                return {
                    "vault_name": vault_name,
                    "vault_type": vault_type,
                    "identity_type": "SystemAssigned",
                    "principal_id": principal_id,
                }
            else:
                return {
                    "vault_name": vault_name,
                    "vault_type": vault_type,
                    "identity_type": "None",
                    "principal_id": None,
                    "message": "Vault does not have managed identity enabled",
                }

        except ValidationError as e:
            return {"error": str(e), "error_type": "validation_error"}
        except Exception as e:
            logger.error(f"Error getting vault identity: {e}")
            return {"error": str(e), "error_type": "azure_error"}

    logger.info("Vault management tools registered")
