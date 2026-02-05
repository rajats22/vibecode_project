"""Quick test for disk backup policy creation with REST API."""
import asyncio
import sys
import os
from datetime import datetime

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.azure_clients.backup_client import AzureBackupClient
from src.config import settings


async def test_disk_policy():
    """Test disk backup policy creation with REST API."""
    subscription_id = settings.get_default_subscription_id()
    backup_client = AzureBackupClient(subscription_id)
    
    # Use existing test vault from previous run
    rg = "mcp-fulltest-0205191218"
    vault = "mcpbkpvault0205191218"
    policy_name = f"TestPolicy-{datetime.now().strftime('%H%M%S')}"
    
    print(f"Testing disk backup policy creation...")
    print(f"Vault: {vault}")
    print(f"Policy: {policy_name}")
    
    try:
        result = await backup_client.create_disk_backup_policy(
            rg, vault, policy_name, 
            backup_frequency_hours=4, 
            retention_days=7
        )
        
        print(f"\n✅ SUCCESS! Policy created:")
        print(f"  ID: {result['id']}")
        print(f"  Name: {result['name']}")
        print(f"  Frequency: Every {result['backup_frequency_hours']} hours")
        print(f"  Retention: {result['retention_days']} days")
        print(f"  API Version: {result.get('api_version')}")
        
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(test_disk_policy())
