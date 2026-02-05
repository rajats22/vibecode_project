"""Network and private endpoint client wrapper."""

from typing import Optional
from azure.mgmt.network import NetworkManagementClient
from azure.mgmt.privatedns import PrivateDnsManagementClient
from src.azure_clients.auth import auth_manager
from src.utils.validators import validate_subscription_id, validate_resource_group_name, validate_azure_resource_id, validate_location
import structlog

logger = structlog.get_logger(__name__)


class AzureNetworkClient:
    """Wrapper for Azure Network and Private DNS operations."""

    def __init__(self, subscription_id: str):
        """
        Initialize network client.

        Args:
            subscription_id: Azure subscription ID
        """
        validate_subscription_id(subscription_id)
        self.subscription_id = subscription_id
        self.credential = auth_manager.get_credential(subscription_id)
        self.network_client = NetworkManagementClient(
            self.credential,
            subscription_id,
            api_version="2024-01-01",
        )
        self.dns_client = PrivateDnsManagementClient(
            self.credential,
            subscription_id,
        )

    async def list_private_dns_zones(
        self,
        resource_group_name: Optional[str] = None,
    ) -> list[dict]:
        """
        List private DNS zones.

        Args:
            resource_group_name: Optional filter by resource group

        Returns:
            List of DNS zone details
        """
        try:
            if resource_group_name:
                validate_resource_group_name(resource_group_name)
                zones = self.dns_client.private_zones.list_by_resource_group(
                    resource_group_name
                )
            else:
                zones = self.dns_client.private_zones.list()

            return [
                {
                    "id": zone.id,
                    "name": zone.name,
                    "location": zone.location,
                    "resource_group": zone.id.split("/")[4] if zone.id else None,
                    "provisioning_state": zone.provisioning_state,
                    "number_of_record_sets": zone.number_of_record_sets,
                    "number_of_virtual_network_links": zone.number_of_virtual_network_links,
                }
                for zone in zones
            ]

        except Exception as e:
            logger.error(f"Error listing private DNS zones: {e}")
            raise

    async def create_private_dns_zone(
        self,
        resource_group_name: str,
        zone_name: str,
        tags: Optional[dict] = None,
    ) -> dict:
        """
        Create a private DNS zone.

        Args:
            resource_group_name: Resource group name
            zone_name: DNS zone name (e.g., privatelink.eastus.backup.windowsazure.net)
            tags: Optional tags

        Returns:
            DNS zone details
        """
        validate_resource_group_name(resource_group_name)

        logger.info(
            f"Creating private DNS zone: {zone_name}",
            resource_group=resource_group_name,
        )

        try:
            from azure.mgmt.privatedns.models import PrivateZone

            zone = PrivateZone(
                location="global",
                tags=tags or {},
            )

            result = self.dns_client.private_zones.begin_create_or_update(
                resource_group_name,
                zone_name,
                zone,
            ).result()

            return {
                "id": result.id,
                "name": result.name,
                "location": result.location,
                "resource_group": resource_group_name,
                "provisioning_state": result.provisioning_state,
            }

        except Exception as e:
            logger.error(f"Error creating private DNS zone: {e}")
            raise

    async def create_vnet_link(
        self,
        resource_group_name: str,
        zone_name: str,
        link_name: str,
        vnet_id: str,
        registration_enabled: bool = False,
    ) -> dict:
        """
        Create a virtual network link to a private DNS zone.

        Args:
            resource_group_name: Resource group name
            zone_name: DNS zone name
            link_name: Link name
            vnet_id: Virtual network resource ID
            registration_enabled: Enable auto-registration

        Returns:
            VNet link details
        """
        validate_resource_group_name(resource_group_name)
        validate_azure_resource_id(vnet_id)

        logger.info(
            f"Creating VNet link: {link_name}",
            zone=zone_name,
            vnet=vnet_id,
        )

        try:
            from azure.mgmt.privatedns.models import VirtualNetworkLink, SubResource

            link = VirtualNetworkLink(
                location="global",
                virtual_network=SubResource(id=vnet_id),
                registration_enabled=registration_enabled,
            )

            result = self.dns_client.virtual_network_links.begin_create_or_update(
                resource_group_name,
                zone_name,
                link_name,
                link,
            ).result()

            return {
                "id": result.id,
                "name": result.name,
                "vnet_id": vnet_id,
                "registration_enabled": result.registration_enabled,
                "provisioning_state": result.provisioning_state,
            }

        except Exception as e:
            logger.error(f"Error creating VNet link: {e}")
            raise

    async def create_dns_a_record(
        self,
        resource_group_name: str,
        zone_name: str,
        record_name: str,
        private_ip: str,
        ttl: int = 300,
    ) -> dict:
        """
        Create a DNS A record in a private DNS zone.

        Args:
            resource_group_name: Resource group name
            zone_name: DNS zone name
            record_name: Record name
            private_ip: Private IP address
            ttl: Time to live in seconds

        Returns:
            DNS record details
        """
        validate_resource_group_name(resource_group_name)

        logger.info(
            f"Creating DNS A record: {record_name}",
            zone=zone_name,
            ip=private_ip,
        )

        try:
            from azure.mgmt.privatedns.models import RecordSet, ARecord

            record_set = RecordSet(
                ttl=ttl,
                a_records=[ARecord(ipv4_address=private_ip)],
            )

            result = self.dns_client.record_sets.create_or_update(
                resource_group_name,
                zone_name,
                "A",
                record_name,
                record_set,
            )

            return {
                "id": result.id,
                "name": result.name,
                "fqdn": result.fqdn,
                "ttl": result.ttl,
                "ip_address": private_ip,
            }

        except Exception as e:
            logger.error(f"Error creating DNS A record: {e}")
            raise

    async def create_private_endpoint(
        self,
        resource_group_name: str,
        endpoint_name: str,
        location: str,
        subnet_id: str,
        private_link_service_id: str,
        group_ids: list[str],
    ) -> dict:
        """
        Create a private endpoint.

        Args:
            resource_group_name: Resource group name
            endpoint_name: Private endpoint name
            location: Azure region
            subnet_id: Subnet resource ID
            private_link_service_id: Resource ID of the service to connect to (vault)
            group_ids: Sub-resource group IDs (e.g., ["AzureBackup", "AzureSiteRecovery"])

        Returns:
            Private endpoint details
        """
        validate_resource_group_name(resource_group_name)
        validate_location(location)
        validate_azure_resource_id(subnet_id)
        validate_azure_resource_id(private_link_service_id)

        logger.info(
            f"Creating private endpoint: {endpoint_name}",
            location=location,
            service=private_link_service_id,
        )

        try:
            from azure.mgmt.network.models import (
                PrivateEndpoint,
                PrivateLinkServiceConnection,
                Subnet,
            )

            private_endpoint = PrivateEndpoint(
                location=location,
                subnet=Subnet(id=subnet_id),
                private_link_service_connections=[
                    PrivateLinkServiceConnection(
                        name=f"{endpoint_name}-connection",
                        private_link_service_id=private_link_service_id,
                        group_ids=group_ids,
                    )
                ],
            )

            result = self.network_client.private_endpoints.begin_create_or_update(
                resource_group_name,
                endpoint_name,
                private_endpoint,
            ).result()

            # Extract private IP from network interface
            private_ip = None
            if result.network_interfaces and len(result.network_interfaces) > 0:
                nic_id = result.network_interfaces[0].id
                # Parse NIC ID to get details
                nic_parts = nic_id.split("/")
                if len(nic_parts) >= 9:
                    nic_rg = nic_parts[4]
                    nic_name = nic_parts[8]
                    nic = self.network_client.network_interfaces.get(nic_rg, nic_name)
                    if nic.ip_configurations and len(nic.ip_configurations) > 0:
                        private_ip = nic.ip_configurations[0].private_ip_address

            return {
                "id": result.id,
                "name": result.name,
                "location": result.location,
                "resource_group": resource_group_name,
                "provisioning_state": result.provisioning_state,
                "private_ip_address": private_ip,
                "subnet_id": subnet_id,
                "connection_state": result.private_link_service_connections[0].private_link_service_connection_state.status
                if result.private_link_service_connections
                else None,
            }

        except Exception as e:
            logger.error(f"Error creating private endpoint: {e}")
            raise

    async def list_private_endpoints(
        self,
        resource_group_name: Optional[str] = None,
    ) -> list[dict]:
        """
        List private endpoints.

        Args:
            resource_group_name: Optional filter by resource group

        Returns:
            List of private endpoint details
        """
        try:
            if resource_group_name:
                validate_resource_group_name(resource_group_name)
                endpoints = self.network_client.private_endpoints.list(resource_group_name)
            else:
                endpoints = self.network_client.private_endpoints.list_by_subscription()

            return [
                {
                    "id": endpoint.id,
                    "name": endpoint.name,
                    "location": endpoint.location,
                    "resource_group": endpoint.id.split("/")[4] if endpoint.id else None,
                    "provisioning_state": endpoint.provisioning_state,
                    "subnet_id": endpoint.subnet.id if endpoint.subnet else None,
                }
                for endpoint in endpoints
            ]

        except Exception as e:
            logger.error(f"Error listing private endpoints: {e}")
            raise

    async def get_private_endpoint_connection_state(
        self,
        vault_id: str,
    ) -> list[dict]:
        """
        Get private endpoint connection states for a vault.

        This would typically use the vault API, not the network API.
        Placeholder for integration with vault client.

        Args:
            vault_id: Vault resource ID

        Returns:
            List of private endpoint connection details
        """
        validate_azure_resource_id(vault_id)

        # This is a placeholder - actual implementation would use
        # RecoveryServicesClient or DataProtectionClient to list
        # private endpoint connections on the vault resource

        logger.info(f"Getting private endpoint connections for vault: {vault_id}")

        return []
