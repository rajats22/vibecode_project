"""RBAC and role assignment client wrapper."""

from typing import Optional
import uuid
from azure.mgmt.authorization import AuthorizationManagementClient
from azure.mgmt.authorization.models import RoleAssignmentCreateParameters
from azure.core.exceptions import ResourceNotFoundError
from src.azure_clients.auth import auth_manager
from src.utils.validators import validate_subscription_id
import structlog

logger = structlog.get_logger(__name__)


# Well-known Azure role definition IDs
ROLE_DEFINITION_IDS = {
    "Disk Backup Reader": "3e5e47e6-65f7-47ef-90b5-e5dd4d455f24",
    "Disk Snapshot Contributor": "7efff54f-a5b4-42b5-a1c5-5411624893ce",
    "Virtual Machine Contributor": "9980e02c-c2be-4d73-94e8-173b1dc7cf3c",
    "Backup Contributor": "5e467623-bb1f-42f4-a55d-6e525e11384b",
    "Backup Operator": "00c29273-979b-4161-815c-10b084fb9324",
    "Reader": "acdd72a7-3385-48ef-bd42-f606fba81ae7",
    "Contributor": "b24988ac-6180-42a0-ab88-20f7382dd24c",
}


class AzureRBACClient:
    """Wrapper for Azure RBAC and authorization operations."""

    def __init__(self, subscription_id: str):
        """
        Initialize RBAC client.

        Args:
            subscription_id: Azure subscription ID
        """
        validate_subscription_id(subscription_id)
        self.subscription_id = subscription_id
        self.credential = auth_manager.get_credential(subscription_id)
        self.client = AuthorizationManagementClient(
            self.credential,
            subscription_id,
            api_version="2022-04-01",
        )

    def get_role_definition_id(self, role_name: str, scope: str) -> str:
        """
        Get role definition ID from role name.

        Args:
            role_name: Role name (e.g., "Disk Backup Reader")
            scope: Scope for the role definition

        Returns:
            Role definition ID
        """
        # Check if it's a well-known role
        if role_name in ROLE_DEFINITION_IDS:
            role_id = ROLE_DEFINITION_IDS[role_name]
            return f"/subscriptions/{self.subscription_id}/providers/Microsoft.Authorization/roleDefinitions/{role_id}"

        # Search for the role definition
        try:
            role_defs = self.client.role_definitions.list(
                scope=scope,
                filter=f"roleName eq '{role_name}'",
            )
            for role_def in role_defs:
                if role_def.role_name == role_name:
                    return role_def.id
        except Exception as e:
            logger.error(f"Error finding role definition for {role_name}: {e}")

        raise ValueError(f"Role definition not found: {role_name}")

    async def list_role_assignments(
        self,
        scope: str,
        principal_id: Optional[str] = None,
    ) -> list[dict]:
        """
        List role assignments at a scope.

        Args:
            scope: Scope to list assignments for
            principal_id: Optional filter by principal ID

        Returns:
            List of role assignment details
        """
        try:
            filter_str = f"principalId eq '{principal_id}'" if principal_id else None

            assignments = self.client.role_assignments.list_for_scope(
                scope=scope,
                filter=filter_str,
            )

            results = []
            for assignment in assignments:
                # Get role definition to get role name
                try:
                    role_def = self.client.role_definitions.get_by_id(
                        assignment.role_definition_id
                    )
                    role_name = role_def.role_name
                except Exception:
                    role_name = "Unknown"

                results.append(
                    {
                        "id": assignment.id,
                        "name": assignment.name,
                        "scope": assignment.scope,
                        "role_definition_id": assignment.role_definition_id,
                        "role_name": role_name,
                        "principal_id": assignment.principal_id,
                        "principal_type": assignment.principal_type,
                    }
                )

            return results
        except Exception as e:
            logger.error(f"Error listing role assignments: {e}")
            raise

    async def check_role_assignment_exists(
        self,
        scope: str,
        principal_id: str,
        role_name: str,
    ) -> tuple[bool, Optional[str]]:
        """
        Check if a role assignment exists.

        Args:
            scope: Scope of the assignment
            principal_id: Principal ID
            role_name: Role name

        Returns:
            Tuple of (exists, assignment_id)
        """
        try:
            assignments = await self.list_role_assignments(scope, principal_id)

            for assignment in assignments:
                if assignment["role_name"] == role_name and assignment["scope"] == scope:
                    return True, assignment["id"]

            return False, None
        except Exception as e:
            logger.error(f"Error checking role assignment: {e}")
            return False, None

    async def create_role_assignment(
        self,
        scope: str,
        principal_id: str,
        role_name: str,
        principal_type: str = "ServicePrincipal",
    ) -> dict:
        """
        Create a role assignment.

        Args:
            scope: Scope for the assignment (resource ID)
            principal_id: Principal ID (managed identity, user, group, service principal)
            role_name: Role name
            principal_type: Type of principal

        Returns:
            Role assignment details
        """
        # Check if assignment already exists
        exists, existing_id = await self.check_role_assignment_exists(
            scope, principal_id, role_name
        )
        if exists:
            logger.info(
                f"Role assignment already exists: {role_name} for {principal_id} at {scope}"
            )
            return {"id": existing_id, "status": "already_exists"}

        # Get role definition ID
        role_definition_id = self.get_role_definition_id(role_name, scope)

        # Generate unique assignment name
        assignment_name = str(uuid.uuid4())

        logger.info(
            f"Creating role assignment: {role_name} for principal {principal_id} at scope {scope}",
            assignment_name=assignment_name,
        )

        try:
            # Use the proper SDK model
            parameters = RoleAssignmentCreateParameters(
                role_definition_id=role_definition_id,
                principal_id=principal_id,
                principal_type=principal_type,
            )
            
            assignment = self.client.role_assignments.create(
                scope=scope,
                role_assignment_name=assignment_name,
                parameters=parameters,
            )

            return {
                "id": assignment.id,
                "name": assignment.name,
                "scope": assignment.scope,
                "role_definition_id": assignment.role_definition_id,
                "role_name": role_name,
                "principal_id": assignment.principal_id,
                "status": "created",
            }
        except Exception as e:
            logger.error(f"Error creating role assignment: {e}")
            raise

    async def delete_role_assignment(self, assignment_id: str) -> bool:
        """
        Delete a role assignment.

        Args:
            assignment_id: Role assignment ID

        Returns:
            True if deleted successfully
        """
        try:
            self.client.role_assignments.delete_by_id(assignment_id)
            logger.info(f"Deleted role assignment: {assignment_id}")
            return True
        except Exception as e:
            logger.error(f"Error deleting role assignment: {e}")
            raise

    async def check_caller_permissions(
        self,
        scope: str,
        actions: list[str],
    ) -> dict:
        """
        Check if the caller has specific permissions at a scope.

        Args:
            scope: Scope to check permissions at
            actions: List of actions to check (e.g., ["Microsoft.Authorization/roleAssignments/write"])

        Returns:
            Dictionary with permission check results
        """
        try:
            # Use the permissions API to check actions
            permissions = self.client.permissions.list_for_resource(scope)

            allowed_actions = set()
            for permission in permissions:
                if permission.actions:
                    allowed_actions.update(permission.actions)

            # Check if all requested actions are allowed
            has_permissions = all(
                any(action in allowed or action.startswith(allowed.rstrip("*"))
                    for allowed in allowed_actions)
                for action in actions
            )

            return {
                "has_permissions": has_permissions,
                "checked_actions": actions,
                "allowed_actions": list(allowed_actions),
            }
        except Exception as e:
            logger.warning(f"Could not check caller permissions: {e}")
            # Return uncertain result if check fails
            return {
                "has_permissions": None,
                "checked_actions": actions,
                "error": str(e),
            }
