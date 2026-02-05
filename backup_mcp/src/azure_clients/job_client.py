"""Job monitoring client wrapper."""

from typing import Optional
from azure.mgmt.recoveryservicesbackup import RecoveryServicesBackupClient
try:
    from azure.mgmt.dataprotection import DataProtectionMgmtClient as DataProtectionClient
except ImportError:
    from azure.mgmt.dataprotection import DataProtectionClient
from src.azure_clients.auth import auth_manager
from src.utils.validators import validate_subscription_id, validate_resource_group_name, validate_vault_name
from src.utils.error_handler import parse_azure_error, ErrorInfo
import structlog

logger = structlog.get_logger(__name__)


class AzureJobClient:
    """Wrapper for Azure Backup job monitoring operations."""

    def __init__(self, subscription_id: str):
        """
        Initialize job client.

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

    async def list_jobs(
        self,
        resource_group_name: str,
        vault_name: str,
        vault_type: str = "recovery_services",
        filter_status: Optional[str] = None,
        filter_operation: Optional[str] = None,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
    ) -> list[dict]:
        """
        List backup jobs in a vault.

        Args:
            resource_group_name: Resource group name
            vault_name: Vault name
            vault_type: Type of vault ("recovery_services" or "backup")
            filter_status: Filter by status (InProgress, Completed, Failed, Cancelled)
            filter_operation: Filter by operation type (Backup, Restore, ConfigureBackup)
            start_time: Start time filter (ISO 8601 format)
            end_time: End time filter (ISO 8601 format)

        Returns:
            List of job details
        """
        validate_resource_group_name(resource_group_name)
        validate_vault_name(vault_name)

        try:
            # Build OData filter query
            filters = []
            if filter_status:
                filters.append(f"status eq '{filter_status}'")
            if filter_operation:
                filters.append(f"operation eq '{filter_operation}'")
            if start_time:
                filters.append(f"startTime ge {start_time}")
            if end_time:
                filters.append(f"endTime le {end_time}")

            filter_query = " and ".join(filters) if filters else None

            if vault_type == "recovery_services":
                jobs = self.backup_client.backup_jobs.list(
                    vault_name,
                    resource_group_name,
                    filter=filter_query,
                )

                results = []
                for job in jobs:
                    job_info = {
                        "id": job.id,
                        "name": job.name,
                        "type": job.type,
                        "properties": {
                            "job_type": job.properties.job_type if hasattr(job.properties, "job_type") else None,
                            "operation": job.properties.operation if hasattr(job.properties, "operation") else None,
                            "status": job.properties.status if hasattr(job.properties, "status") else None,
                            "start_time": str(job.properties.start_time) if hasattr(job.properties, "start_time") and job.properties.start_time else None,
                            "end_time": str(job.properties.end_time) if hasattr(job.properties, "end_time") and job.properties.end_time else None,
                            "duration": job.properties.duration if hasattr(job.properties, "duration") else None,
                        },
                    }

                    # Add entity information
                    if hasattr(job.properties, "entity_friendly_name"):
                        job_info["properties"]["entity_name"] = job.properties.entity_friendly_name

                    # Add error details if present
                    if hasattr(job.properties, "error_details") and job.properties.error_details:
                        error = job.properties.error_details[0] if job.properties.error_details else None
                        if error:
                            job_info["properties"]["error"] = {
                                "code": error.code if hasattr(error, "code") else None,
                                "message": error.message if hasattr(error, "message") else None,
                                "recommendations": error.recommendations if hasattr(error, "recommendations") else [],
                            }

                    results.append(job_info)

                return results

            else:  # backup vault
                jobs = self.dp_client.jobs.list(
                    resource_group_name,
                    vault_name,
                )

                results = []
                for job in jobs:
                    job_info = {
                        "id": job.id,
                        "name": job.name,
                        "type": job.type,
                        "properties": {
                            "operation": job.properties.operation_category if hasattr(job.properties, "operation_category") else None,
                            "status": job.properties.status if hasattr(job.properties, "status") else None,
                            "start_time": str(job.properties.start_time) if hasattr(job.properties, "start_time") else None,
                            "end_time": str(job.properties.end_time) if hasattr(job.properties, "end_time") else None,
                            "progress_enabled": job.properties.is_user_triggered if hasattr(job.properties, "is_user_triggered") else None,
                        },
                    }

                    # Add error details if present
                    if hasattr(job.properties, "error_details") and job.properties.error_details:
                        error = job.properties.error_details[0] if job.properties.error_details else None
                        if error:
                            job_info["properties"]["error"] = {
                                "code": error.code if hasattr(error, "code") else None,
                                "message": error.message if hasattr(error, "message") else None,
                            }

                    results.append(job_info)

                return results

        except Exception as e:
            logger.error(f"Error listing jobs: {e}")
            raise

    async def get_job_details(
        self,
        resource_group_name: str,
        vault_name: str,
        job_name: str,
        vault_type: str = "recovery_services",
    ) -> dict:
        """
        Get detailed information about a specific job.

        Args:
            resource_group_name: Resource group name
            vault_name: Vault name
            job_name: Job name/ID
            vault_type: Type of vault

        Returns:
            Job details including status, progress, and errors
        """
        validate_resource_group_name(resource_group_name)
        validate_vault_name(vault_name)

        try:
            if vault_type == "recovery_services":
                job = self.backup_client.job_details.get(
                    vault_name,
                    resource_group_name,
                    job_name,
                )

                job_details = {
                    "id": job.id,
                    "name": job.name,
                    "type": job.type,
                    "status": job.properties.status if hasattr(job.properties, "status") else None,
                    "operation": job.properties.operation if hasattr(job.properties, "operation") else None,
                    "start_time": str(job.properties.start_time) if hasattr(job.properties, "start_time") and job.properties.start_time else None,
                    "end_time": str(job.properties.end_time) if hasattr(job.properties, "end_time") and job.properties.end_time else None,
                    "duration": job.properties.duration if hasattr(job.properties, "duration") else None,
                    "percent_complete": None,
                }

                # Extract percent complete if available
                if hasattr(job.properties, "extended_info"):
                    extended = job.properties.extended_info
                    if hasattr(extended, "progress_percentage"):
                        job_details["percent_complete"] = extended.progress_percentage

                # Add entity information
                if hasattr(job.properties, "entity_friendly_name"):
                    job_details["entity_name"] = job.properties.entity_friendly_name

                # Extract error details
                if hasattr(job.properties, "error_details") and job.properties.error_details:
                    errors = []
                    for error in job.properties.error_details:
                        error_dict = {
                            "code": error.code if hasattr(error, "code") else None,
                            "message": error.message if hasattr(error, "message") else None,
                            "recommendations": error.recommendations if hasattr(error, "recommendations") else [],
                        }
                        errors.append(error_dict)
                    job_details["errors"] = errors

                return job_details

            else:  # backup vault
                job = self.dp_client.jobs.get(
                    resource_group_name,
                    vault_name,
                    job_name,
                )

                job_details = {
                    "id": job.id,
                    "name": job.name,
                    "type": job.type,
                    "status": job.properties.status if hasattr(job.properties, "status") else None,
                    "operation": job.properties.operation_category if hasattr(job.properties, "operation_category") else None,
                    "start_time": str(job.properties.start_time) if hasattr(job.properties, "start_time") else None,
                    "end_time": str(job.properties.end_time) if hasattr(job.properties, "end_time") else None,
                    "percent_complete": job.properties.progress_percentage if hasattr(job.properties, "progress_percentage") else None,
                }

                # Extract error details
                if hasattr(job.properties, "error_details") and job.properties.error_details:
                    errors = []
                    for error in job.properties.error_details:
                        error_dict = {
                            "code": error.code if hasattr(error, "code") else None,
                            "message": error.message if hasattr(error, "message") else None,
                        }
                        errors.append(error_dict)
                    job_details["errors"] = errors

                return job_details

        except Exception as e:
            logger.error(f"Error getting job details: {e}")
            raise

    async def get_job_errors(
        self,
        resource_group_name: str,
        vault_name: str,
        job_name: str,
        vault_type: str = "recovery_services",
    ) -> list[ErrorInfo]:
        """
        Get error details from a failed job.

        Args:
            resource_group_name: Resource group name
            vault_name: Vault name
            job_name: Job name/ID
            vault_type: Type of vault

        Returns:
            List of ErrorInfo objects with parsed error details
        """
        job_details = await self.get_job_details(
            resource_group_name,
            vault_name,
            job_name,
            vault_type,
        )

        errors = []
        if "errors" in job_details:
            for error_dict in job_details["errors"]:
                error_info = ErrorInfo(
                    code=error_dict.get("code", "UnknownError"),
                    message=error_dict.get("message", "No error message available"),
                    recommendations=error_dict.get("recommendations", []),
                    details=error_dict,
                )
                errors.append(error_info)

        return errors
