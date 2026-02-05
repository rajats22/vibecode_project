"""Main MCP Server for Azure Backup operations."""

import asyncio
import logging
from mcp.server import Server
from src.config import settings
from src.tools.vault_tools import register_vault_tools
from src.tools.backup_tools import register_backup_tools
from src.tools.monitoring_tools import register_monitoring_tools
from src.tools.restore_tools import register_restore_tools
from src.tools.identity_tools import register_identity_tools
from src.tools.network_tools import register_network_tools
import structlog
import sys

# Configure structured logging
structlog.configure(
    processors=[
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.add_log_level,
        structlog.processors.JSONRenderer(),
    ],
    wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
    context_class=dict,
    logger_factory=structlog.PrintLoggerFactory(),
    cache_logger_on_first_use=True,
)

logger = structlog.get_logger(__name__)


def create_server() -> Server:
    """
    Create and configure the MCP server.

    Returns:
        Configured MCP Server instance
    """
    server = Server(
        name="Azure Backup MCP Server",
        version="1.0.0",
    )

    # Add server info handler
    @server.list_resources()
    async def list_resources() -> list[dict]:
        """List available resources."""
        return [
            {
                "uri": "azure://backup/vaults",
                "name": "Azure Backup Vaults",
                "description": "Recovery Services and Backup vaults",
                "mimeType": "application/json",
            },
            {
                "uri": "azure://backup/protected-items",
                "name": "Protected Items",
                "description": "VMs and disks protected by backup",
                "mimeType": "application/json",
            },
            {
                "uri": "azure://backup/jobs",
                "name": "Backup Jobs",
                "description": "Backup and restore job status",
                "mimeType": "application/json",
            },
        ]

    @server.list_prompts()
    async def list_prompts() -> list[dict]:
        """List available prompts."""
        return [
            {
                "name": "setup_vm_backup",
                "description": "Guide to set up VM backup with all prerequisites",
                "arguments": [
                    {
                        "name": "vm_resource_id",
                        "description": "VM resource ID",
                        "required": True,
                    }
                ],
            },
            {
                "name": "troubleshoot_failed_backup",
                "description": "Troubleshoot and fix failed backup jobs",
                "arguments": [
                    {
                        "name": "job_id",
                        "description": "Failed job ID",
                        "required": True,
                    }
                ],
            },
        ]

    # Register all tool modules
    logger.info("Registering MCP tools...")
    register_vault_tools(server)
    register_backup_tools(server)
    register_monitoring_tools(server)
    register_restore_tools(server)
    register_identity_tools(server)
    register_network_tools(server)
    logger.info("All MCP tools registered successfully")

    return server


async def main():
    """Main entry point for the MCP server."""
    logger.info(
        "Starting Azure Backup MCP Server",
        version="1.0.0",
        subscriptions=len(settings.get_subscription_ids()),
        host=settings.server_host,
        port=settings.server_port,
    )

    try:
        # Create server
        server = create_server()

        # Log configuration
        logger.info(
            "Server configuration",
            subscription_ids=settings.get_subscription_ids(),
            default_subscription=settings.get_default_subscription_id(),
            consent_json_threshold=settings.consent_json_threshold,
        )

        # Run server
        logger.info("MCP Server ready to accept connections")
        
        # The mcp library handles the server lifecycle
        # This is a simplified startup - actual implementation depends on MCP SDK version
        await server.run()

    except KeyboardInterrupt:
        logger.info("Server shutdown requested")
    except Exception as e:
        logger.error(f"Server error: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Server stopped")
