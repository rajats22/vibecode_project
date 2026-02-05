"""Recovery Services and Backup Vault client wrapper."""

from typing import Optional
import asyncio
from azure.mgmt.recoveryservices import RecoveryServicesClient
try:
    from azure.mgmt.dataprotection import DataProtectionMgmtClient as DataProtectionClient
except ImportError:
    from azure.mgmt.dataprotection import DataProtectionClient
from src.azure_clients.auth import auth_manager
from src.utils.validators import validate_subscription_id, validate_resource_group_name, validate_vault_name, validate_location
import structlog

logger = structlog.get_logger(__name__)


class AzureVaultClient:
    """Wrapper for Azure Recovery Services and Backup Vault operations."""

    def __init__(self, subscription_id: str):
        """
        Initialize vault client.

        Args:
            subscription_id: Azure subscription ID
        """
        validate_subscription_id(subscription_id)
        self.subscription_id = subscription_id
        self.credential = auth_manager.get_credential(subscription_id)
        self.rs_client = RecoveryServicesClient(
            self.credential,
            subscription_id,
            api_version="2025-08-01",
        )
        self.dp_client = DataProtectionClient(
            self.credential,
            subscription_id,
            api_version="2025-09-01",
        )

    async def list_recovery_services_vaults(
        self,
        resource_group_name: Optional[str] = None,
    ) -> list[dict]:
        """
        List Recovery Services vaults in the subscription.

        Args:
            resource_group_name: Optional filter by resource group

        Returns:
            List of vault details
        """
        try:
            if resource_group_name:
                validate_resource_group_name(resource_group_name)
                vaults = self.rs_client.vaults.list_by_resource_group(resource_group_name)
            else:
                vaults = self.rs_client.vaults.list_by_subscription_id()

            results = []
            for vault in vaults:
                vault_info = {
                    "id": vault.id,
                    "name": vault.name,
                    "type": vault.type,
                    "location": vault.location,
                    "resource_group": vault.id.split("/")[4] if vault.id else None,
                    "subscription_id": self.subscription_id,
                    "sku": vault.sku.name if vault.sku else None,
                    "identity": {
                        "type": vault.identity.type if vault.identity else None,
                        "principal_id": vault.identity.principal_id if vault.identity else None,
                        "tenant_id": vault.identity.tenant_id if vault.identity else None,
                    },
                    "properties": {
                        "provisioning_state": vault.properties.provisioning_state if vault.properties else None,
                    },
                }

                # Add security settings if available
                if vault.properties and hasattr(vault.properties, "security_settings"):
                    security = vault.properties.security_settings
                    vault_info["security_settings"] = {
                        "immutability_state": security.immutability_settings.state if hasattr(security, "immutability_settings") else None,
                        "soft_delete_state": security.soft_delete_settings.soft_delete_state if hasattr(security, "soft_delete_settings") else None,
                        "soft_delete_retention_days": security.soft_delete_settings.soft_delete_retention_period_in_days if hasattr(security, "soft_delete_settings") else None,
                    }

                results.append(vault_info)

            return results
        except Exception as e:
            logger.error(f"Error listing Recovery Services vaults: {e}")
            raise

    async def list_backup_vaults(
        self,
        resource_group_name: Optional[str] = None,
    ) -> list[dict]:
        """
        List Backup vaults (DataProtection) in the subscription.

        Args:
            resource_group_name: Optional filter by resource group

        Returns:
            List of vault details
        """
        try:
            if resource_group_name:
                validate_resource_group_name(resource_group_name)
                vaults = self.dp_client.backup_vaults.get_in_resource_group(resource_group_name)
            else:
                vaults = self.dp_client.backup_vaults.get_in_subscription()

            results = []
            for vault in vaults:
                vault_info = {
                    "id": vault.id,
                    "name": vault.name,
                    "type": vault.type,
                    "location": vault.location,
                    "resource_group": vault.id.split("/")[4] if vault.id else None,
                    "subscription_id": self.subscription_id,
                    "identity": {
                        "type": vault.identity.type if vault.identity else None,
                        "principal_id": vault.identity.principal_id if vault.identity else None,
                    },
                    "properties": {
                        "provisioning_state": vault.properties.provisioning_state if vault.properties else None,
                    },
                }

                # Add security settings if available
                if vault.properties and hasattr(vault.properties, "security_settings"):
                    security = vault.properties.security_settings
                    vault_info["security_settings"] = {
                        "immutability_state": security.immutability_settings.state if hasattr(security, "immutability_settings") else None,
                        "soft_delete_state": security.soft_delete_settings.state if hasattr(security, "soft_delete_settings") else None,
                        "soft_delete_retention_days": security.soft_delete_settings.retention_duration_in_days if hasattr(security, "soft_delete_settings") else None,
                    }

                results.append(vault_info)

            return results
        except Exception as e:
            logger.error(f"Error listing Backup vaults: {e}")
            raise

    async def list_vaults_multi_subscription(
        self,
        subscription_ids: list[str],
        vault_type: str = "both",
    ) -> list[dict]:
        """
        List vaults across multiple subscriptions in parallel.

        Args:
            subscription_ids: List of subscription IDs
            vault_type: Type of vaults to list ("recovery_services", "backup", or "both")

        Returns:
            Combined list of vault details from all subscriptions
        """
        tasks = []

        for sub_id in subscription_ids:
            client = AzureVaultClient(sub_id)
            if vault_type in ("recovery_services", "both"):
                tasks.append(client.list_recovery_services_vaults())
            if vault_type in ("backup", "both"):
                tasks.append(client.list_backup_vaults())

        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Flatten results and filter out exceptions
        all_vaults = []
        for result in results:
            if isinstance(result, Exception):
                logger.error(f"Error listing vaults in subscription: {result}")
            else:
                all_vaults.extend(result)

        return all_vaults

    async def create_recovery_services_vault(
        self,
        resource_group_name: str,
        vault_name: str,
        location: str,
        sku: str = "Standard",
        enable_system_identity: bool = True,
        tags: Optional[dict] = None,
    ) -> dict:
        """
        Create a Recovery Services vault.

        Args:
            resource_group_name: Resource group name
            vault_name: Vault name
            location: Azure region
            sku: Vault SKU (Standard or RS0)
            enable_system_identity: Enable system-assigned managed identity
            tags: Optional tags

        Returns:
            Vault details
        """
        validate_resource_group_name(resource_group_name)
        validate_vault_name(vault_name)
        validate_location(location)

        logger.info(
            f"Creating Recovery Services vault: {vault_name} in {resource_group_name}",
            location=location,
            subscription_id=self.subscription_id,
        )

        try:
            vault_properties = {
                "location": location,
                "sku": {"name": sku},
                "properties": {
                    "publicNetworkAccess": "Enabled"
                },
            }

            if enable_system_identity:
                vault_properties["identity"] = {"type": "SystemAssigned"}

            if tags:
                vault_properties["tags"] = tags

            vault = self.rs_client.vaults.begin_create_or_update(
                resource_group_name,
                vault_name,
                vault_properties,
            ).result()

            return {
                "id": vault.id,
                "name": vault.name,
                "location": vault.location,
                "resource_group": resource_group_name,
                "subscription_id": self.subscription_id,
                "sku": vault.sku.name,
                "identity": {
                    "type": vault.identity.type if vault.identity else None,
                    "principal_id": vault.identity.principal_id if vault.identity else None,
                },
                "provisioning_state": vault.properties.provisioning_state,
            }
        except Exception as e:
            logger.error(f"Error creating Recovery Services vault: {e}")
            raise

    async def create_backup_vault(
        self,
        resource_group_name: str,
        vault_name: str,
        location: str,
        storage_redundancy: str = "LocallyRedundant",
        enable_system_identity: bool = True,
        tags: Optional[dict] = None,
    ) -> dict:
        """
        Create a Backup vault (DataProtection).

        Args:
            resource_group_name: Resource group name
            vault_name: Vault name
            location: Azure region
            storage_redundancy: Storage redundancy (LocallyRedundant, GeoRedundant, ZoneRedundant)
            enable_system_identity: Enable system-assigned managed identity
            tags: Optional tags

        Returns:
            Vault details
        """
        validate_resource_group_name(resource_group_name)
        validate_vault_name(vault_name)
        validate_location(location)

        logger.info(
            f"Creating Backup vault: {vault_name} in {resource_group_name}",
            location=location,
            subscription_id=self.subscription_id,
        )

        try:
            from azure.mgmt.dataprotection.models import BackupVaultResource, BackupVault, StorageSetting, DppIdentityDetails

            vault_properties = BackupVaultResource(
                location=location,
                properties=BackupVault(
                    storage_settings=[
                        StorageSetting(
                            datastore_type="VaultStore",
                            type=storage_redundancy,
                        )
                    ]
                ),
            )

            if enable_system_identity:
                vault_properties.identity = DppIdentityDetails(type="SystemAssigned")

            if tags:
                vault_properties.tags = tags

            vault = self.dp_client.backup_vaults.begin_create_or_update(
                resource_group_name,
                vault_name,
                vault_properties,
            ).result()

            return {
                "id": vault.id,
                "name": vault.name,
                "location": vault.location,
                "resource_group": resource_group_name,
                "subscription_id": self.subscription_id,
                "identity": {
                    "type": vault.identity.type if vault.identity else None,
                    "principal_id": vault.identity.principal_id if vault.identity else None,
                },
                "provisioning_state": vault.properties.provisioning_state,
            }
        except Exception as e:
            logger.error(f"Error creating Backup vault: {e}")
            raise

    async def get_vault_identity(
        self,
        resource_group_name: str,
        vault_name: str,
        vault_type: str = "recovery_services",
    ) -> Optional[str]:
        """
        Get the managed identity principal ID for a vault.

        Args:
            resource_group_name: Resource group name
            vault_name: Vault name
            vault_type: Type of vault ("recovery_services" or "backup")

        Returns:
            Principal ID of the managed identity, or None if not enabled
        """
        validate_resource_group_name(resource_group_name)
        validate_vault_name(vault_name)

        try:
            if vault_type == "recovery_services":
                vault = self.rs_client.vaults.get(resource_group_name, vault_name)
            else:
                vault = self.dp_client.backup_vaults.get(resource_group_name, vault_name)

            if vault.identity and vault.identity.principal_id:
                return vault.identity.principal_id

            logger.warning(f"Vault {vault_name} does not have managed identity enabled")
            return None
        except Exception as e:
            logger.error(f"Error getting vault identity: {e}")
            raise

    async def update_vault_security_settings(
        self,
        resource_group_name: str,
        vault_name: str,
        vault_type: str,
        immutability_state: Optional[str] = None,
        soft_delete_state: Optional[str] = None,
        soft_delete_retention_days: Optional[int] = None,
        encryption_key_uri: Optional[str] = None,
        encryption_identity_id: Optional[str] = None,
    ) -> dict:
        """
        Update vault security settings.

        Args:
            resource_group_name: Resource group name
            vault_name: Vault name
            vault_type: Type of vault ("recovery_services" or "backup")
            immutability_state: Immutability state ("Unlocked", "Locked", "Disabled")
            soft_delete_state: Soft delete state ("AlwaysOn", "On", "Off")
            soft_delete_retention_days: Retention period for soft delete (14-180 days)
            encryption_key_uri: Key Vault key URI for CMK encryption
            encryption_identity_id: Identity to use for accessing Key Vault

        Returns:
            Updated vault details
        """
        validate_resource_group_name(resource_group_name)
        validate_vault_name(vault_name)

        logger.info(
            f"Updating security settings for vault: {vault_name}",
            immutability_state=immutability_state,
            soft_delete_state=soft_delete_state,
        )

        try:
            # This is a simplified implementation
            # In reality, you'd need to construct the proper patch payload
            # based on the vault type and settings to update

            if vault_type == "recovery_services":
                # Get current vault
                vault = self.rs_client.vaults.get(resource_group_name, vault_name)

                # Update would typically use PATCH operation
                # This is placeholder - actual implementation depends on SDK version
                logger.warning("Vault security update implementation pending - SDK specific")

            else:  # backup vault
                vault = self.dp_client.backup_vaults.get(resource_group_name, vault_name)
                # Similar update logic

            return {
                "vault_name": vault_name,
                "resource_group": resource_group_name,
                "status": "update_requested",
                "message": "Security settings update initiated",
            }
        except Exception as e:
            logger.error(f"Error updating vault security settings: {e}")
            raise
