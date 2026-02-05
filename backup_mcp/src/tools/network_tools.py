"""MCP tools for network and private endpoint operations."""

from typing import Optional
from mcp.server import Server
from src.azure_clients.network_client import AzureNetworkClient
from src.azure_clients.resource_client import AzureResourceClient
from src.utils.consent_manager import create_combined_proposal, ResourceSpec, ConsentActionType
from src.utils.validators import parse_resource_id
import structlog

logger = structlog.get_logger(__name__)

mcp_server: Optional[Server] = None


def register_network_tools(server: Server):
    """Register network and private endpoint tools with the MCP server."""
    global mcp_server
    mcp_server = server

    @server.call_tool()
    async def list_private_dns_zones(
        subscription_id: str,
        resource_group: Optional[str] = None,
    ) -> list[dict]:
        """
        List private DNS zones in a subscription.

        Args:
            subscription_id: Azure subscription ID
            resource_group: Optional filter by resource group

        Returns:
            List of DNS zone details
        """
        try:
            network_client = AzureNetworkClient(subscription_id)
            return await network_client.list_private_dns_zones(resource_group)

        except Exception as e:
            logger.error(f"Error listing private DNS zones: {e}")
            return {"error": str(e), "error_type": "azure_error"}

    @server.call_tool()
    async def create_private_dns_zone(
        subscription_id: str,
        resource_group: str,
        zone_name: str,
        create_rg_if_missing: bool = True,
        tags: Optional[dict] = None,
    ) -> dict:
        """
        Create a private DNS zone.

        Args:
            subscription_id: Azure subscription ID
            resource_group: Resource group name
            zone_name: DNS zone name (e.g., privatelink.eastus.backup.windowsazure.net)
            create_rg_if_missing: Create resource group if missing
            tags: Optional tags

        Returns:
            DNS zone details or consent proposal
        """
        try:
            resource_client = AzureResourceClient(subscription_id)
            rg_exists = await resource_client.check_resource_group_exists(resource_group)

            if not rg_exists:
                if not create_rg_if_missing:
                    return {
                        "error": f"Resource group '{resource_group}' does not exist",
                        "error_type": "resource_not_found",
                    }

                # Generate consent proposal
                resources = [
                    ResourceSpec(
                        resource_type="Resource Group",
                        name=resource_group,
                        location="global",
                        subscription_id=subscription_id,
                    ),
                    ResourceSpec(
                        resource_type="Private DNS Zone",
                        name=zone_name,
                        location="global",
                        resource_group=resource_group,
                        subscription_id=subscription_id,
                    ),
                ]

                consent = create_combined_proposal(
                    action_type=ConsentActionType.CREATE_DNS_ZONE,
                    description=f"Create private DNS zone '{zone_name}' in new resource group",
                    resources=resources,
                    roles=[],
                )

                return {
                    "requires_consent": True,
                    "consent_proposal": consent,
                    "message": "Resource group does not exist. Please review and approve.",
                }

            # Create DNS zone
            network_client = AzureNetworkClient(subscription_id)
            return await network_client.create_private_dns_zone(
                resource_group,
                zone_name,
                tags,
            )

        except Exception as e:
            logger.error(f"Error creating private DNS zone: {e}")
            return {"error": str(e), "error_type": "azure_error"}

    @server.call_tool()
    async def create_private_endpoint_for_vault(
        subscription_id: str,
        vault_resource_id: str,
        endpoint_name: str,
        endpoint_resource_group: str,
        endpoint_location: str,
        subnet_id: str,
        vnet_id: str,
        dns_zone_id: Optional[str] = None,
        create_dns_zone: bool = False,
        dns_zone_resource_group: Optional[str] = None,
        create_rg_if_missing: bool = True,
    ) -> dict:
        """
        Create a private endpoint for an Azure Backup vault.

        This operation requires explicit customer consent and creates:
        - Private endpoint
        - Optional: Private DNS zone
        - VNet link
        - DNS A record

        Args:
            subscription_id: Azure subscription ID
            vault_resource_id: Vault resource ID
            endpoint_name: Private endpoint name
            endpoint_resource_group: Endpoint resource group
            endpoint_location: Endpoint location
            subnet_id: Subnet resource ID
            vnet_id: VNet resource ID
            dns_zone_id: Existing DNS zone ID (if not creating new)
            create_dns_zone: Create new DNS zone
            dns_zone_resource_group: DNS zone resource group (if creating)
            create_rg_if_missing: Create resource groups if missing

        Returns:
            Private endpoint details or consent proposal with full documentation
        """
        try:
            vault_parsed = parse_resource_id(vault_resource_id)
            vault_location = vault_parsed.get("location", endpoint_location)

            # Determine DNS zone name
            dns_zone_name = f"privatelink.{vault_location}.backup.windowsazure.net"

            # Check prerequisites
            resource_client = AzureResourceClient(subscription_id)
            endpoint_rg_exists = await resource_client.check_resource_group_exists(endpoint_resource_group)

            resources_to_create = []

            if not endpoint_rg_exists:
                if not create_rg_if_missing:
                    return {
                        "error": f"Endpoint resource group '{endpoint_resource_group}' does not exist",
                        "error_type": "resource_not_found",
                    }
                resources_to_create.append(
                    ResourceSpec(
                        resource_type="Resource Group",
                        name=endpoint_resource_group,
                        location=endpoint_location,
                        subscription_id=subscription_id,
                    )
                )

            resources_to_create.append(
                ResourceSpec(
                    resource_type="Private Endpoint",
                    name=endpoint_name,
                    location=endpoint_location,
                    resource_group=endpoint_resource_group,
                    subscription_id=subscription_id,
                    properties={
                        "vault": vault_resource_id,
                        "subnet": subnet_id,
                        "group_ids": ["AzureBackup", "AzureSiteRecovery"],
                    },
                )
            )

            if create_dns_zone:
                if not dns_zone_resource_group:
                    dns_zone_resource_group = endpoint_resource_group

                dns_rg_exists = await resource_client.check_resource_group_exists(dns_zone_resource_group)
                if not dns_rg_exists and create_rg_if_missing:
                    resources_to_create.append(
                        ResourceSpec(
                            resource_type="Resource Group",
                            name=dns_zone_resource_group,
                            location="global",
                            subscription_id=subscription_id,
                        )
                    )

                resources_to_create.extend([
                    ResourceSpec(
                        resource_type="Private DNS Zone",
                        name=dns_zone_name,
                        location="global",
                        resource_group=dns_zone_resource_group,
                        subscription_id=subscription_id,
                    ),
                    ResourceSpec(
                        resource_type="Virtual Network Link",
                        name=f"{endpoint_name}-vnet-link",
                        location="global",
                        resource_group=dns_zone_resource_group,
                        subscription_id=subscription_id,
                        properties={"vnet": vnet_id, "dns_zone": dns_zone_name},
                    ),
                ])

            # Generate detailed consent proposal
            consent = create_combined_proposal(
                action_type=ConsentActionType.CREATE_PRIVATE_ENDPOINT,
                description=f"Create private endpoint for vault with complete DNS configuration",
                resources=resources_to_create,
                roles=[],
                estimated_time="5-10 minutes",
                warnings=[
                    "After creating private endpoint, disable public network access on the vault",
                    "Ensure proper NSG rules on the subnet allow traffic",
                    "Verify VNet DNS settings point to private DNS",
                    "Private endpoint will create network interface with private IP",
                ],
            )

            return {
                "requires_consent": True,
                "consent_proposal": consent,
                "message": "Private endpoint creation requires explicit approval. Review all resources and network configuration.",
                "next_steps": [
                    "1. Approve this proposal",
                    "2. Wait for private endpoint provisioning",
                    "3. Verify DNS resolution",
                    "4. Disable public access on vault",
                    "5. Test connectivity from VNet",
                ],
            }

        except Exception as e:
            logger.error(f"Error creating private endpoint: {e}")
            return {"error": str(e), "error_type": "azure_error"}

    logger.info("Network tools registered")
