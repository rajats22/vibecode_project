"""Quick test to validate RBAC fix."""
import asyncio
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.azure_clients.rbac_client import AzureRBACClient
from src.config import settings


async def test_rbac_fix():
    """Test RBAC role assignment with the fixed code."""
    subscription_id = settings.get_default_subscription_id()
    rbac_client = AzureRBACClient(subscription_id)
    
    # Use existing resources from E2E test
    rg_name = "mcp-e2e-test-02052041"
    vault_principal_id = "305ba6aa-15fe-4720-b17e-891090093393"  # From test
    
    scope = f"/subscriptions/{subscription_id}/resourceGroups/{rg_name}"
    
    print(f"Testing RBAC role assignment fix...")
    print(f"Scope: {scope}")
    print(f"Principal: {vault_principal_id}")
    print(f"Role: Virtual Machine Contributor")
    
    try:
        result = await rbac_client.create_role_assignment(
            scope=scope,
            principal_id=vault_principal_id,
            role_name="Virtual Machine Contributor",
            principal_type="ServicePrincipal"
        )
        
        print(f"\n[SUCCESS] Role assignment created!")
        print(f"  Assignment ID: {result['id']}")
        print(f"  Status: {result['status']}")
        print(f"  Role: {result['role_name']}")
        
        return True
        
    except Exception as e:
        print(f"\n[ERROR] {str(e)}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = asyncio.run(test_rbac_fix())
    sys.exit(0 if success else 1)
