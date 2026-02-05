"""Restore operations client wrapper."""

from typing import Optional
from azure.mgmt.recoveryservicesbackup import RecoveryServicesBackupClient
try:
    from azure.mgmt.dataprotection import DataProtectionMgmtClient as DataProtectionClient
except ImportError:
    from azure.mgmt.dataprotection import DataProtectionClient
from src.azure_clients.auth import auth_manager
from src.utils.validators import validate_subscription_id, validate_resource_group_name, validate_vault_name, validate_azure_resource_id, parse_resource_id
import structlog

logger = structlog.get_logger(__name__)


class AzureRestoreClient:
    """Wrapper for Azure Backup restore operations."""

    def __init__(self, subscription_id: str):
        """
        Initialize restore client.

        Args:
            subscription_id: Azure subscription ID
        """
        validate_subscription_id(subscription_id)
        self.subscription_id = subscription_id
        self.credential = auth_manager.get_credential(subscription_id)
        self.backup_client = RecoveryServicesBackupClient(
            self.credential,
            subscription_id,
            api_version="2025-08-01",
        )
        self.dp_client = DataProtectionClient(
            self.credential,
            subscription_id,
            api_version="2025-09-01",
        )

    async def list_recovery_points(
        self,
        resource_group_name: str,
        vault_name: str,
        protected_item_name: str,
        vault_type: str = "recovery_services",
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> list[dict]:
        """
        List recovery points for a protected item.

        Args:
            resource_group_name: Resource group name
            vault_name: Vault name
            protected_item_name: Protected item or backup instance name
            vault_type: Type of vault ("recovery_services" or "backup")
            start_date: Start date filter (ISO 8601)
            end_date: End date filter (ISO 8601)

        Returns:
            List of recovery point details
        """
        validate_resource_group_name(resource_group_name)
        validate_vault_name(vault_name)

        try:
            # Build filter query
            filters = []
            if start_date:
                filters.append(f"startDate eq '{start_date}'")
            if end_date:
                filters.append(f"endDate eq '{end_date}'")
            filter_query = " and ".join(filters) if filters else None

            if vault_type == "recovery_services":
                # Parse protected item name to get container info
                parts = protected_item_name.split(";")
                if len(parts) >= 4:
                    fabric_name = "Azure"
                    container_name = f"IaasVMContainer;iaasvmcontainerv2;{parts[2]};{parts[3]}"
                else:
                    raise ValueError(f"Invalid protected item name format: {protected_item_name}")

                recovery_points = self.backup_client.recovery_points.list(
                    vault_name,
                    resource_group_name,
                    fabric_name,
                    container_name,
                    protected_item_name,
                    filter=filter_query,
                )

                results = []
                for rp in recovery_points:
                    rp_info = {
                        "id": rp.id,
                        "name": rp.name,
                        "type": rp.type,
                        "properties": {
                            "recovery_point_type": rp.properties.recovery_point_type if hasattr(rp.properties, "recovery_point_type") else None,
                            "recovery_point_time": str(rp.properties.recovery_point_time) if hasattr(rp.properties, "recovery_point_time") else None,
                        },
                    }
                    results.append(rp_info)

                return results

            else:  # backup vault
                recovery_points = self.dp_client.recovery_points.list(
                    resource_group_name,
                    vault_name,
                    protected_item_name,
                )

                results = []
                for rp in recovery_points:
                    rp_info = {
                        "id": rp.id,
                        "name": rp.name,
                        "type": rp.type,
                        "properties": {
                            "recovery_point_time": str(rp.properties.recovery_point_time) if hasattr(rp.properties, "recovery_point_time") else None,
                        },
                    }
                    results.append(rp_info)

                return results

        except Exception as e:
            logger.error(f"Error listing recovery points: {e}")
            raise

    async def trigger_vm_restore(
        self,
        resource_group_name: str,
        vault_name: str,
        protected_item_name: str,
        recovery_point_id: str,
        target_resource_group_id: str,
        target_storage_account_id: str,
        restore_type: str = "RestoreDisks",
        target_location: Optional[str] = None,
        create_new_vm: bool = False,
        target_vm_name: Optional[str] = None,
    ) -> dict:
        """
        Trigger a restore operation for an Azure VM.

        Args:
            resource_group_name: Vault resource group name
            vault_name: Vault name
            protected_item_name: Protected item name
            recovery_point_id: Recovery point ID to restore from
            target_resource_group_id: Target resource group for restored resources
            target_storage_account_id: Storage account for restore operation
            restore_type: Restore type (RestoreDisks, AlternateLocation, OriginalLocation)
            target_location: Target location for restore
            create_new_vm: Whether to create a new VM
            target_vm_name: Name for the new VM (if create_new_vm is True)

        Returns:
            Restore operation details
        """
        validate_resource_group_name(resource_group_name)
        validate_vault_name(vault_name)
        validate_azure_resource_id(target_resource_group_id)
        validate_azure_resource_id(target_storage_account_id)

        logger.info(
            f"Triggering VM restore: {protected_item_name}",
            vault=vault_name,
            recovery_point=recovery_point_id,
            restore_type=restore_type,
        )

        try:
            # Parse protected item name to get container info
            parts = protected_item_name.split(";")
            if len(parts) >= 4:
                fabric_name = "Azure"
                container_name = f"IaasVMContainer;iaasvmcontainerv2;{parts[2]};{parts[3]}"
            else:
                raise ValueError(f"Invalid protected item name format: {protected_item_name}")

            from azure.mgmt.recoveryservicesbackup.models import RestoreRequestResource

            restore_request = RestoreRequestResource(
                properties={
                    "objectType": "IaasVMRestoreRequest",
                    "recoveryPointId": recovery_point_id,
                    "recoveryType": restore_type,
                    "storageAccountId": target_storage_account_id,
                    "region": target_location or "eastus",
                    "createNewCloudService": False,
                    "originalStorageAccountOption": False,
                    "encryptionDetails": {
                        "encryptionEnabled": False
                    },
                }
            )

            if create_new_vm and target_vm_name:
                restore_request.properties["targetVirtualMachineId"] = f"{target_resource_group_id}/providers/Microsoft.Compute/virtualMachines/{target_vm_name}"

            result = self.backup_client.restores.begin_trigger(
                vault_name,
                resource_group_name,
                fabric_name,
                container_name,
                protected_item_name,
                recovery_point_id,
                restore_request,
            )

            return {
                "status": "initiated",
                "protected_item": protected_item_name,
                "recovery_point": recovery_point_id,
                "restore_type": restore_type,
                "target_resource_group": target_resource_group_id,
                "message": "VM restore initiated. Use get_job_status to track progress.",
            }

        except Exception as e:
            logger.error(f"Error triggering VM restore: {e}")
            raise

    async def trigger_disk_restore(
        self,
        resource_group_name: str,
        vault_name: str,
        backup_instance_name: str,
        recovery_point_id: str,
        target_disk_resource_id: str,
    ) -> dict:
        """
        Trigger a restore operation for an Azure Disk.

        Args:
            resource_group_name: Vault resource group name
            vault_name: Vault name
            backup_instance_name: Backup instance name
            recovery_point_id: Recovery point ID to restore from
            target_disk_resource_id: Target disk resource ID for restore

        Returns:
            Restore operation details
        """
        validate_resource_group_name(resource_group_name)
        validate_vault_name(vault_name)
        validate_azure_resource_id(target_disk_resource_id)

        logger.info(
            f"Triggering disk restore: {backup_instance_name}",
            vault=vault_name,
            recovery_point=recovery_point_id,
        )

        try:
            disk_parsed = parse_resource_id(target_disk_resource_id)

            from azure.mgmt.dataprotection.models import AzureBackupRecoveryPointBasedRestoreRequest

            restore_request = {
                "objectType": "AzureBackupRecoveryPointBasedRestoreRequest",
                "recoveryPointId": recovery_point_id,
                "sourceDataStoreType": "OperationalStore",
                "restoreTargetInfo": {
                    "objectType": "RestoreTargetInfo",
                    "recoveryOption": "FailIfExists",
                    "restoreLocation": disk_parsed.get("location", ""),
                    "datasourceInfo": {
                        "datasourceType": "Microsoft.Compute/disks",
                        "objectType": "Datasource",
                        "resourceID": target_disk_resource_id,
                        "resourceLocation": disk_parsed.get("location", ""),
                        "resourceName": disk_parsed["resource_name"],
                    },
                },
            }

            result = self.dp_client.backup_instances.begin_trigger_restore(
                resource_group_name,
                vault_name,
                backup_instance_name,
                restore_request,
            )

            return {
                "status": "initiated",
                "backup_instance": backup_instance_name,
                "recovery_point": recovery_point_id,
                "target_disk": target_disk_resource_id,
                "message": "Disk restore initiated. Use get_job_status to track progress.",
            }

        except Exception as e:
            logger.error(f"Error triggering disk restore: {e}")
            raise
