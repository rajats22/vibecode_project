"""Resource management client wrapper."""

from typing import Optional
from azure.mgmt.resource import ResourceManagementClient
from azure.core.exceptions import ResourceNotFoundError
from src.azure_clients.auth import auth_manager
from src.utils.validators import validate_subscription_id, validate_resource_group_name, validate_location
import structlog

logger = structlog.get_logger(__name__)


class AzureResourceClient:
    """Wrapper for Azure Resource Management operations."""

    def __init__(self, subscription_id: str):
        """
        Initialize resource client.

        Args:
            subscription_id: Azure subscription ID
        """
        validate_subscription_id(subscription_id)
        self.subscription_id = subscription_id
        self.credential = auth_manager.get_credential(subscription_id)
        self.client = ResourceManagementClient(self.credential, subscription_id)

    async def check_resource_group_exists(self, resource_group_name: str) -> bool:
        """
        Check if a resource group exists.

        Args:
            resource_group_name: Resource group name

        Returns:
            True if exists, False otherwise
        """
        validate_resource_group_name(resource_group_name)

        try:
            self.client.resource_groups.get(resource_group_name)
            return True
        except ResourceNotFoundError:
            return False
        except Exception as e:
            logger.error(f"Error checking resource group existence: {e}")
            raise

    async def create_resource_group(
        self,
        resource_group_name: str,
        location: str,
        tags: Optional[dict] = None,
    ) -> dict:
        """
        Create a resource group.

        Args:
            resource_group_name: Resource group name
            location: Azure region
            tags: Optional tags

        Returns:
            Resource group details
        """
        validate_resource_group_name(resource_group_name)
        validate_location(location)

        logger.info(
            f"Creating resource group: {resource_group_name} in {location}",
            subscription_id=self.subscription_id,
        )

        try:
            rg = self.client.resource_groups.create_or_update(
                resource_group_name,
                {
                    "location": location,
                    "tags": tags or {},
                },
            )

            return {
                "name": rg.name,
                "location": rg.location,
                "id": rg.id,
                "provisioning_state": rg.properties.provisioning_state,
                "tags": rg.tags,
            }
        except Exception as e:
            logger.error(f"Error creating resource group: {e}")
            raise

    async def get_resource_group(self, resource_group_name: str) -> dict:
        """
        Get resource group details.

        Args:
            resource_group_name: Resource group name

        Returns:
            Resource group details
        """
        validate_resource_group_name(resource_group_name)

        try:
            rg = self.client.resource_groups.get(resource_group_name)
            return {
                "name": rg.name,
                "location": rg.location,
                "id": rg.id,
                "provisioning_state": rg.properties.provisioning_state,
                "tags": rg.tags,
            }
        except Exception as e:
            logger.error(f"Error getting resource group: {e}")
            raise

    async def list_resource_groups(self) -> list[dict]:
        """
        List all resource groups in the subscription.

        Returns:
            List of resource group details
        """
        try:
            rgs = self.client.resource_groups.list()
            return [
                {
                    "name": rg.name,
                    "location": rg.location,
                    "id": rg.id,
                    "provisioning_state": rg.properties.provisioning_state,
                }
                for rg in rgs
            ]
        except Exception as e:
            logger.error(f"Error listing resource groups: {e}")
            raise
