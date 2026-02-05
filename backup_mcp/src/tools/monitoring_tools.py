"""MCP tools for monitoring and job operations."""

from typing import Optional
from mcp.server import Server
from src.azure_clients.job_client import AzureJobClient
from src.utils.error_handler import generate_fix_proposal, format_fix_proposal
import structlog

logger = structlog.get_logger(__name__)

mcp_server: Optional[Server] = None


def register_monitoring_tools(server: Server):
    """Register monitoring and job tools with the MCP server."""
    global mcp_server
    mcp_server = server

    @server.call_tool()
    async def list_backup_jobs(
        subscription_id: str,
        vault_name: str,
        resource_group: str,
        vault_type: str = "recovery_services",
        filter_status: Optional[str] = None,
        filter_operation: Optional[str] = None,
    ) -> list[dict]:
        """
        List backup jobs in a vault.

        Args:
            subscription_id: Azure subscription ID
            vault_name: Vault name
            resource_group: Resource group name
            vault_type: Type of vault ("recovery_services" or "backup")
            filter_status: Filter by status (InProgress, Completed, Failed)
            filter_operation: Filter by operation (Backup, Restore, ConfigureBackup)

        Returns:
            List of job details
        """
        try:
            job_client = AzureJobClient(subscription_id)
            return await job_client.list_jobs(
                resource_group,
                vault_name,
                vault_type,
                filter_status,
                filter_operation,
            )

        except Exception as e:
            logger.error(f"Error listing backup jobs: {e}")
            return {"error": str(e), "error_type": "azure_error"}

    @server.call_tool()
    async def get_job_status(
        subscription_id: str,
        vault_name: str,
        resource_group: str,
        job_name: str,
        vault_type: str = "recovery_services",
    ) -> dict:
        """
        Get detailed status of a backup job.

        Args:
            subscription_id: Azure subscription ID
            vault_name: Vault name
            resource_group: Resource group name
            job_name: Job name/ID
            vault_type: Type of vault

        Returns:
            Job status and details
        """
        try:
            job_client = AzureJobClient(subscription_id)
            return await job_client.get_job_details(
                resource_group,
                vault_name,
                job_name,
                vault_type,
            )

        except Exception as e:
            logger.error(f"Error getting job status: {e}")
            return {"error": str(e), "error_type": "azure_error"}

    @server.call_tool()
    async def diagnose_job_errors(
        subscription_id: str,
        vault_name: str,
        resource_group: str,
        job_name: str,
        vault_type: str = "recovery_services",
    ) -> dict:
        """
        Diagnose errors in a failed job and provide fix proposals.

        Args:
            subscription_id: Azure subscription ID
            vault_name: Vault name
            resource_group: Resource group name
            job_name: Job name/ID
            vault_type: Type of vault

        Returns:
            Error analysis and fix proposals
        """
        try:
            job_client = AzureJobClient(subscription_id)
            errors = await job_client.get_job_errors(
                resource_group,
                vault_name,
                job_name,
                vault_type,
            )

            if not errors:
                return {
                    "job_name": job_name,
                    "status": "no_errors_found",
                    "message": "Job has no error details available",
                }

            # Generate fix proposals for each error
            diagnostics = []
            for error_info in errors:
                fix_proposal = generate_fix_proposal(error_info)
                if fix_proposal:
                    diagnostics.append({
                        "error_code": error_info.code,
                        "error_message": error_info.message,
                        "fix_proposal": format_fix_proposal(fix_proposal),
                        "automated_fix_available": fix_proposal.automated_fix_available,
                    })
                else:
                    diagnostics.append({
                        "error_code": error_info.code,
                        "error_message": error_info.message,
                        "recommendations": error_info.recommendations,
                        "automated_fix_available": False,
                    })

            return {
                "job_name": job_name,
                "vault_name": vault_name,
                "error_count": len(errors),
                "diagnostics": diagnostics,
            }

        except Exception as e:
            logger.error(f"Error diagnosing job errors: {e}")
            return {"error": str(e), "error_type": "azure_error"}

    logger.info("Monitoring tools registered")
