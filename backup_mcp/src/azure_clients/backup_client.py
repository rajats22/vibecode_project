"""Backup operations client wrapper."""

from typing import Optional
import asyncio
from datetime import datetime, timedelta
from azure.mgmt.recoveryservicesbackup import RecoveryServicesBackupClient
try:
    from azure.mgmt.dataprotection import DataProtectionMgmtClient as DataProtectionClient
except ImportError:
    from azure.mgmt.dataprotection import DataProtectionClient
from src.azure_clients.auth import auth_manager
from src.utils.validators import validate_subscription_id, validate_resource_group_name, validate_vault_name, validate_azure_resource_id, parse_resource_id
import structlog

logger = structlog.get_logger(__name__)


class AzureBackupClient:
    """Wrapper for Azure Backup operations."""

    def __init__(self, subscription_id: str):
        """
        Initialize backup client.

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

    async def list_protected_items(
        self,
        resource_group_name: str,
        vault_name: str,
        vault_type: str = "recovery_services",
        filter_query: Optional[str] = None,
    ) -> list[dict]:
        """
        List protected items in a vault.

        Args:
            resource_group_name: Resource group name
            vault_name: Vault name
            vault_type: Type of vault ("recovery_services" or "backup")
            filter_query: Optional OData filter (e.g., "backupManagementType eq 'AzureIaasVM'")

        Returns:
            List of protected item details
        """
        validate_resource_group_name(resource_group_name)
        validate_vault_name(vault_name)

        try:
            if vault_type == "recovery_services":
                items = self.backup_client.backup_protected_items.list(
                    vault_name,
                    resource_group_name,
                    filter=filter_query,
                )

                results = []
                for item in items:
                    item_info = {
                        "id": item.id,
                        "name": item.name,
                        "type": item.type,
                        "properties": {
                            "backup_management_type": item.properties.backup_management_type if hasattr(item.properties, "backup_management_type") else None,
                            "workload_type": item.properties.workload_type if hasattr(item.properties, "workload_type") else None,
                            "protection_state": item.properties.protection_state if hasattr(item.properties, "protection_state") else None,
                            "last_backup_time": str(item.properties.last_backup_time) if hasattr(item.properties, "last_backup_time") and item.properties.last_backup_time else None,
                            "policy_id": item.properties.policy_id if hasattr(item.properties, "policy_id") else None,
                        },
                    }

                    # Add source resource ID for VMs
                    if hasattr(item.properties, "source_resource_id"):
                        item_info["properties"]["source_resource_id"] = item.properties.source_resource_id

                    # Add VM-specific details
                    if hasattr(item.properties, "virtual_machine_id"):
                        item_info["properties"]["virtual_machine_id"] = item.properties.virtual_machine_id

                    results.append(item_info)

                return results

            else:  # backup vault
                instances = self.dp_client.backup_instances.list(
                    resource_group_name,
                    vault_name,
                )

                results = []
                for instance in instances:
                    instance_info = {
                        "id": instance.id,
                        "name": instance.name,
                        "type": instance.type,
                        "properties": {
                            "datasource_type": instance.properties.data_source_info.datasource_type if hasattr(instance.properties, "data_source_info") else None,
                            "datasource_id": instance.properties.data_source_info.resource_id if hasattr(instance.properties, "data_source_info") else None,
                            "policy_id": instance.properties.policy_info.policy_id if hasattr(instance.properties, "policy_info") else None,
                            "protection_state": instance.properties.current_protection_state if hasattr(instance.properties, "current_protection_state") else None,
                        },
                    }
                    results.append(instance_info)

                return results

        except Exception as e:
            logger.error(f"Error listing protected items: {e}")
            raise

    async def enable_vm_backup(
        self,
        resource_group_name: str,
        vault_name: str,
        vm_resource_id: str,
        policy_id: str,
    ) -> dict:
        """
        Enable backup protection for an Azure VM.

        Args:
            resource_group_name: Vault resource group name
            vault_name: Vault name
            vm_resource_id: VM resource ID
            policy_id: Backup policy resource ID

        Returns:
            Operation details with job location
        """
        validate_resource_group_name(resource_group_name)
        validate_vault_name(vault_name)
        validate_azure_resource_id(vm_resource_id)

        # Parse VM resource ID to construct container and item names
        vm_parsed = parse_resource_id(vm_resource_id)
        vm_name = vm_parsed["resource_name"]
        vm_rg = vm_parsed["resource_group"]

        # Construct naming per Azure Backup conventions
        fabric_name = "Azure"
        container_name = f"IaasVMContainer;iaasvmcontainerv2;{vm_rg};{vm_name}"
        protected_item_name = f"VM;iaasvmcontainerv2;{vm_rg};{vm_name}"

        logger.info(
            f"Enabling VM backup: {vm_name}",
            vault=vault_name,
            policy_id=policy_id,
        )

        try:
            # Create protection container
            from azure.mgmt.recoveryservicesbackup.models import ProtectedItemResource

            protected_item = ProtectedItemResource(
                properties={
                    "protectedItemType": "Microsoft.Compute/virtualMachines",
                    "sourceResourceId": vm_resource_id,
                    "policyId": policy_id,
                }
            )

            result = self.backup_client.protected_items.create_or_update(
                vault_name,
                resource_group_name,
                fabric_name,
                container_name,
                protected_item_name,
                protected_item,
            )

            return {
                "status": "initiated",
                "protected_item_name": protected_item_name,
                "container_name": container_name,
                "vm_resource_id": vm_resource_id,
                "message": "VM backup configuration initiated. Use get_job_status to track progress.",
            }

        except Exception as e:
            logger.error(f"Error enabling VM backup: {e}")
            raise

    async def enable_disk_backup(
        self,
        resource_group_name: str,
        vault_name: str,
        disk_resource_id: str,
        policy_id: str,
        snapshot_resource_group_id: str,
    ) -> dict:
        """
        Enable backup protection for an Azure Disk.

        Args:
            resource_group_name: Vault resource group name
            vault_name: Vault name
            disk_resource_id: Disk resource ID
            policy_id: Backup policy resource ID
            snapshot_resource_group_id: Resource group ID where snapshots will be stored

        Returns:
            Operation details with job ID
        """
        validate_resource_group_name(resource_group_name)
        validate_vault_name(vault_name)
        validate_azure_resource_id(disk_resource_id)

        disk_parsed = parse_resource_id(disk_resource_id)
        disk_name = disk_parsed["resource_name"]
        disk_rg = disk_parsed["resource_group"]

        logger.info(
            f"Enabling disk backup: {disk_name}",
            vault=vault_name,
            snapshot_rg=snapshot_resource_group_id,
        )

        try:
            # Get disk location from Azure
            from azure.mgmt.compute import ComputeManagementClient
            from src.azure_clients.auth import auth_manager
            
            compute_credential = auth_manager.get_credential(self.subscription_id)
            compute_client = ComputeManagementClient(compute_credential, self.subscription_id)
            disk = compute_client.disks.get(disk_rg, disk_name)
            disk_location = disk.location
            
            from azure.mgmt.dataprotection.models import BackupInstanceResource, BackupInstance, Datasource, DatasourceSet, PolicyInfo

            backup_instance_name = f"{disk_name}-backup-instance"

            backup_instance = BackupInstanceResource(
                properties=BackupInstance(
                    object_type="BackupInstance",
                    data_source_info=Datasource(
                        datasource_type="Microsoft.Compute/disks",
                        object_type="Datasource",
                        resource_id=disk_resource_id,
                        resource_location=disk_location,
                        resource_name=disk_name,
                        resource_type="Microsoft.Compute/disks",
                        resource_uri=disk_resource_id,
                    ),
                    policy_info=PolicyInfo(
                        policy_id=policy_id,
                        policy_parameters={
                            "dataStoreParametersList": [
                                {
                                    "objectType": "AzureOperationalStoreParameters",
                                    "dataStoreType": "OperationalStore",
                                    "resourceGroupId": snapshot_resource_group_id,
                                }
                            ]
                        },
                    ),
                    identity_details={
                        "useSystemAssignedIdentity": True
                    },
                )
            )

            result = self.dp_client.backup_instances.begin_create_or_update(
                resource_group_name,
                vault_name,
                backup_instance_name,
                backup_instance,
            )

            operation = result.result()

            return {
                "status": "initiated",
                "backup_instance_name": backup_instance_name,
                "disk_resource_id": disk_resource_id,
                "snapshot_resource_group": snapshot_resource_group_id,
                "message": "Disk backup configuration initiated. Use get_job_status to track progress.",
            }

        except Exception as e:
            logger.error(f"Error enabling disk backup: {e}")
            raise

    async def trigger_backup(
        self,
        resource_group_name: str,
        vault_name: str,
        vault_type: str,
        protected_item_name: str,
        retention_days: int = 30,
    ) -> dict:
        """
        Trigger an on-demand backup.

        Args:
            resource_group_name: Resource group name
            vault_name: Vault name
            vault_type: Type of vault ("recovery_services" or "backup")
            protected_item_name: Name of protected item
            retention_days: Retention period in days

        Returns:
            Job details
        """
        validate_resource_group_name(resource_group_name)
        validate_vault_name(vault_name)

        logger.info(
            f"Triggering backup for: {protected_item_name}",
            vault=vault_name,
            retention_days=retention_days,
        )

        try:
            if vault_type == "recovery_services":
                # Parse protected item name to get container info
                # Format: VM;iaasvmcontainerv2;{rg};{vmname}
                parts = protected_item_name.split(";")
                if len(parts) >= 4:
                    fabric_name = "Azure"
                    container_name = f"IaasVMContainer;iaasvmcontainerv2;{parts[2]};{parts[3]}"
                else:
                    raise ValueError(f"Invalid protected item name format: {protected_item_name}")

                expiry_time = datetime.utcnow() + timedelta(days=retention_days)

                from azure.mgmt.recoveryservicesbackup.models import BackupRequestResource

                backup_request = BackupRequestResource(
                    properties={
                        "objectType": "IaasVMBackupRequest",
                        "recoveryPointExpiryTimeInUTC": expiry_time.isoformat() + "Z",
                    }
                )

                result = self.backup_client.backups.begin_trigger(
                    vault_name,
                    resource_group_name,
                    fabric_name,
                    container_name,
                    protected_item_name,
                    backup_request,
                )

                # Extract job ID from response headers
                job_id = "check_vault_jobs"  # Placeholder - actual job ID from operation

                return {
                    "status": "triggered",
                    "protected_item": protected_item_name,
                    "retention_until": expiry_time.isoformat(),
                    "message": f"Backup triggered. Use get_job_status with vault {vault_name} to track progress.",
                }

            else:  # backup vault
                result = self.dp_client.backup_instances.begin_adhoc_backup(
                    resource_group_name,
                    vault_name,
                    protected_item_name,
                    {
                        "backupRuleOptions": {
                            "ruleName": "BackupNow",
                            "triggerOption": {"retentionTagOverride": "Default"},
                        }
                    },
                )

                operation = result.result()

                return {
                    "status": "triggered",
                    "backup_instance": protected_item_name,
                    "message": "Disk backup triggered. Use get_job_status to track progress.",
                }

        except Exception as e:
            logger.error(f"Error triggering backup: {e}")
            raise

    async def create_vm_backup_policy(
        self,
        resource_group_name: str,
        vault_name: str,
        policy_name: str,
        schedule_time: str = "02:00",
        schedule_frequency: str = "Daily",
        retention_daily_count: int = 30,
        retention_weekly_count: int = 12,
        instant_restore_days: int = 2,
    ) -> dict:
        """
        Create a backup policy for Azure VMs.

        Args:
            resource_group_name: Resource group name
            vault_name: Vault name
            policy_name: Policy name
            schedule_time: Backup time in HH:MM format
            schedule_frequency: Frequency (Daily or Weekly)
            retention_daily_count: Daily retention count
            retention_weekly_count: Weekly retention count
            instant_restore_days: Instant restore retention days (1-5)

        Returns:
            Policy details
        """
        validate_resource_group_name(resource_group_name)
        validate_vault_name(vault_name)

        logger.info(f"Creating VM backup policy: {policy_name}", vault=vault_name)

        try:
            from azure.mgmt.recoveryservicesbackup.models import ProtectionPolicyResource

            schedule_run_time = f"2024-01-01T{schedule_time}:00Z"

            policy = ProtectionPolicyResource(
                properties={
                    "backupManagementType": "AzureIaasVM",
                    "schedulePolicy": {
                        "schedulePolicyType": "SimpleSchedulePolicy",
                        "scheduleRunFrequency": schedule_frequency,
                        "scheduleRunTimes": [schedule_run_time],
                    },
                    "retentionPolicy": {
                        "retentionPolicyType": "LongTermRetentionPolicy",
                        "dailySchedule": {
                            "retentionTimes": [schedule_run_time],
                            "retentionDuration": {
                                "count": retention_daily_count,
                                "durationType": "Days",
                            },
                        },
                        "weeklySchedule": {
                            "daysOfTheWeek": ["Sunday"],
                            "retentionTimes": [schedule_run_time],
                            "retentionDuration": {
                                "count": retention_weekly_count,
                                "durationType": "Weeks",
                            },
                        },
                    },
                    "instantRpRetentionRangeInDays": instant_restore_days,
                }
            )

            result = self.backup_client.protection_policies.create_or_update(
                vault_name,
                resource_group_name,
                policy_name,
                policy,
            )

            return {
                "id": result.id,
                "name": result.name,
                "type": result.type,
                "schedule_frequency": schedule_frequency,
                "schedule_time": schedule_time,
                "retention_daily": retention_daily_count,
                "retention_weekly": retention_weekly_count,
                "instant_restore_days": instant_restore_days,
            }

        except Exception as e:
            logger.error(f"Error creating VM backup policy: {e}")
            raise

    async def create_disk_backup_policy(
        self,
        resource_group_name: str,
        vault_name: str,
        policy_name: str,
        backup_frequency_hours: int = 4,
        retention_days: int = 7,
    ) -> dict:
        """
        Create a backup policy for Azure Disks using REST API.

        Args:
            resource_group_name: Resource group name
            vault_name: Vault name
            policy_name: Policy name
            backup_frequency_hours: Backup frequency in hours (1, 2, 4, 6, 8, 12, 24)
            retention_days: Retention period in days

        Returns:
            Policy details
        """
        validate_resource_group_name(resource_group_name)
        validate_vault_name(vault_name)

        logger.info(f"Creating disk backup policy: {policy_name}", vault=vault_name)

        try:
            from azure.core.pipeline import Pipeline
            from azure.core.rest import HttpRequest
            
            # Construct repeating time interval for schedule
            interval = f"R/2024-01-01T00:00:00+00:00/PT{backup_frequency_hours}H"

            # Complete policy structure with taggingCriteria for Azure Data Protection API 2023-05-01
            policy_body = {
                "properties": {
                    "policyRules": [
                        {
                            "backupParameters": {
                                "backupType": "Incremental",
                                "objectType": "AzureBackupParams",
                            },
                            "trigger": {
                                "schedule": {
                                    "repeatingTimeIntervals": [interval],
                                    "timeZone": "UTC"
                                },
                                "taggingCriteria": [
                                    {
                                        "tagInfo": {
                                            "tagName": "Default",
                                            "id": f"Default_{backup_frequency_hours}h"
                                        },
                                        "criteria": None,
                                        "isDefault": True,
                                        "taggingPriority": 99
                                    }
                                ],
                                "objectType": "ScheduleBasedTriggerContext",
                            },
                            "dataStore": {
                                "dataStoreType": "OperationalStore",
                                "objectType": "DataStoreInfoBase",
                            },
                            "name": f"BackupHourly-{backup_frequency_hours}h",
                            "objectType": "AzureBackupRule",
                        },
                        {
                            "isDefault": True,
                            "lifecycles": [
                                {
                                    "deleteAfter": {
                                        "objectType": "AbsoluteDeleteOption",
                                        "duration": f"P{retention_days}D",
                                    },
                                    "targetDataStoreCopySettings": [],
                                    "sourceDataStore": {
                                        "dataStoreType": "OperationalStore",
                                        "objectType": "DataStoreInfoBase",
                                    },
                                }
                            ],
                            "name": "Default",
                            "objectType": "AzureRetentionRule",
                        },
                    ],
                    "datasourceTypes": ["Microsoft.Compute/disks"],
                    "objectType": "BackupPolicy",
                }
            }

            # Use REST API directly with the correct API version
            url = (
                f"https://management.azure.com/subscriptions/{self.subscription_id}/"
                f"resourceGroups/{resource_group_name}/providers/Microsoft.DataProtection/"
                f"backupVaults/{vault_name}/backupPolicies/{policy_name}?api-version=2023-05-01"
            )

            # Make the REST API call using the dataprotection client's pipeline
            import json
            request = HttpRequest(
                method="PUT",
                url=url,
                json=policy_body
            )
            
            # Use the SDK's underlying transport with proper authentication
            credential = auth_manager.get_credential(self.subscription_id)
            from azure.core.pipeline.transport import RequestsTransport
            from azure.core.pipeline.policies import BearerTokenCredentialPolicy
            
            transport = RequestsTransport()
            auth_policy = BearerTokenCredentialPolicy(
                credential, "https://management.azure.com/.default"
            )
            
            # Create pipeline and execute request
            from azure.core.pipeline import Pipeline
            pipeline = Pipeline(transport=transport, policies=[auth_policy])
            response = pipeline.run(request)
            
            if response.http_response.status_code not in [200, 201]:
                error_text = response.http_response.text()
                raise Exception(f"Failed to create policy: {error_text}")
            
            result = response.http_response.json()

            return {
                "id": result.get("id"),
                "name": result.get("name"),
                "type": result.get("type"),
                "backup_frequency_hours": backup_frequency_hours,
                "retention_days": retention_days,
                "datasource_types": ["Microsoft.Compute/disks"],
                "api_version": "2023-05-01"
            }

        except Exception as e:
            logger.error(f"Error creating disk backup policy: {e}")
            raise

    async def list_backup_policies(
        self,
        resource_group_name: str,
        vault_name: str,
        vault_type: str = "recovery_services",
    ) -> list[dict]:
        """
        List backup policies in a vault.

        Args:
            resource_group_name: Resource group name
            vault_name: Vault name
            vault_type: Type of vault

        Returns:
            List of policy details
        """
        validate_resource_group_name(resource_group_name)
        validate_vault_name(vault_name)

        try:
            if vault_type == "recovery_services":
                policies = self.backup_client.protection_policies.list(
                    vault_name,
                    resource_group_name,
                )

                return [
                    {
                        "id": policy.id,
                        "name": policy.name,
                        "type": policy.type,
                        "backup_management_type": policy.properties.backup_management_type if hasattr(policy.properties, "backup_management_type") else None,
                    }
                    for policy in policies
                ]

            else:  # backup vault
                policies = self.dp_client.backup_policies.list(
                    resource_group_name,
                    vault_name,
                )

                return [
                    {
                        "id": policy.id,
                        "name": policy.name,
                        "type": policy.type,
                    }
                    for policy in policies
                ]

        except Exception as e:
            logger.error(f"Error listing backup policies: {e}")
            raise
