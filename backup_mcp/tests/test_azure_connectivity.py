"""Azure connectivity test."""
import asyncio
import sys
import os

# Add src to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.azure_clients.vault_client import AzureVaultClient
from src.azure_clients.resource_client import AzureResourceClient
from src.config import settings


async def test_azure_connectivity():
    """Test connectivity to Azure subscription."""
    print("=" * 70)
    print("Azure Connectivity Test")
    print("=" * 70)
    
    subscription_id = settings.get_default_subscription_id()
    print(f"\n📋 Testing with subscription: {subscription_id}")
    print(f"🏢 Tenant: {settings.azure_tenant_id}")
    
    try:
        # Test 1: List resource groups
        print("\n" + "=" * 70)
        print("Test 1: List Resource Groups")
        print("=" * 70)
        
        resource_client = AzureResourceClient(subscription_id)
        rgs = await resource_client.list_resource_groups()
        
        print(f"✅ Successfully connected to Azure!")
        print(f"✅ Found {len(rgs)} resource group(s):")
        for rg in rgs[:10]:  # Show first 10
            print(f"   - {rg['name']} ({rg['location']})")
        
        if len(rgs) > 10:
            print(f"   ... and {len(rgs) - 10} more")
        
        # Test 2: List Recovery Services Vaults
        print("\n" + "=" * 70)
        print("Test 2: List Recovery Services Vaults")
        print("=" * 70)
        
        vault_client = AzureVaultClient(subscription_id)
        rs_vaults = await vault_client.list_recovery_services_vaults()
        
        print(f"✅ Found {len(rs_vaults)} Recovery Services vault(s)")
        for vault in rs_vaults:
            print(f"   - {vault['name']} in {vault['location']}")
            if vault.get('identity', {}).get('principal_id'):
                print(f"     Identity: {vault['identity']['principal_id']}")
        
        # Test 3: List Backup Vaults
        print("\n" + "=" * 70)
        print("Test 3: List Backup Vaults (DataProtection)")
        print("=" * 70)
        
        backup_vaults = await vault_client.list_backup_vaults()
        
        print(f"✅ Found {len(backup_vaults)} Backup vault(s)")
        for vault in backup_vaults:
            print(f"   - {vault['name']} in {vault['location']}")
            if vault.get('identity', {}).get('principal_id'):
                print(f"     Identity: {vault['identity']['principal_id']}")
        
        # Summary
        print("\n" + "=" * 70)
        print("TEST SUMMARY")
        print("=" * 70)
        print(f"✅ Azure Authentication: SUCCESS")
        print(f"✅ Subscription Access: SUCCESS")
        print(f"✅ Resource Groups: {len(rgs)}")
        print(f"✅ Recovery Services Vaults: {len(rs_vaults)}")
        print(f"✅ Backup Vaults: {len(backup_vaults)}")
        print("\n🎉 All connectivity tests passed!")
        print("=" * 70)
        
        return True
        
    except Exception as e:
        print(f"\n❌ Error: {e}")
        print(f"\nError type: {type(e).__name__}")
        
        import traceback
        print("\nFull traceback:")
        traceback.print_exc()
        
        print("\n💡 Troubleshooting:")
        print("   1. Make sure Azure CLI is installed and logged in:")
        print("      az login --tenant 04446319-5517-4764-b6e6-1dbb0367e9ab")
        print("   2. Verify subscription access:")
        print("      az account show")
        print("   3. Check permissions on the subscription")
        
        return False


if __name__ == "__main__":
    success = asyncio.run(test_azure_connectivity())
    sys.exit(0 if success else 1)
