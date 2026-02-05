"""Final validation test for disk backup policy with REST API."""
import asyncio
import sys
import os
from datetime import datetime

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.azure_clients.vault_client import AzureVaultClient
from src.azure_clients.resource_client import AzureResourceClient
from src.azure_clients.backup_client import AzureBackupClient
from src.config import settings


async def main():
    """Create minimal infrastructure and test disk policy creation."""
    subscription_id = settings.get_default_subscription_id()
    timestamp = datetime.now().strftime('%m%d%H%M%S')
    rg_name = f"test-policy-{timestamp}"
    vault_name = f"vault{timestamp}"
    policy_name = "HourlyDiskPolicy"
    location = "eastus"
    
    print("=" * 70)
    print("DISK BACKUP POLICY REST API TEST")
    print("=" * 70)
    
    try:
        # Step 1: Create resource group
        print(f"\n[1/3] Creating resource group: {rg_name}")
        resource_client = AzureResourceClient(subscription_id)
        await resource_client.create_resource_group(rg_name, location, {"test": "disk-policy"})
        print(f"✅ Resource group created")
        
        # Step 2: Create backup vault
        print(f"\n[2/3] Creating backup vault: {vault_name}")
        vault_client = AzureVaultClient(subscription_id)
        vault = await vault_client.create_backup_vault(
            rg_name, vault_name, location, "LocallyRedundant", True
        )
        print(f"✅ Backup vault created")
        print(f"   ID: {vault['id']}")
        
        # Step 3: Create disk backup policy using REST API
        print(f"\n[3/3] Creating disk backup policy: {policy_name}")
        print(f"   Using REST API with taggingCriteria...")
        backup_client = AzureBackupClient(subscription_id)
        
        policy = await backup_client.create_disk_backup_policy(
            rg_name, vault_name, policy_name,
            backup_frequency_hours=4,
            retention_days=7
        )
        
        print(f"\n🎉 SUCCESS! Disk backup policy created via REST API!")
        print(f"   Policy ID: {policy['id']}")
        print(f"   Policy Name: {policy['name']}")
        print(f"   Frequency: Every {policy['backup_frequency_hours']} hours")
        print(f"   Retention: {policy['retention_days']} days")
        print(f"   API Version: {policy.get('api_version')}")
        
        print(f"\n" + "=" * 70)
        print("✅ DISK BACKUP POLICY CREATION WORKING!")
        print("=" * 70)
        
        print(f"\nCleanup command:")
        print(f"az group delete --name {rg_name} --yes --no-wait")
        
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())
