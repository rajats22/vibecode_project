# Testing Guide: Azure Backup MCP Server with Real Subscription

This guide provides step-by-step instructions for testing the Azure Backup MCP Server with an actual Azure subscription.

## Prerequisites

### Azure Resources
- **Azure Subscription** with Owner or Contributor + User Access Administrator role
- **Test Virtual Machine** (can be a small B1s VM)
- **Test Managed Disk** (can be a small 4GB disk)
- **Virtual Network and Subnet** (for private endpoint testing)

### Local Environment
- Python 3.11 or higher
- Azure CLI installed
- Git (to clone the repository)
- ~$5-10 Azure credits (for testing resources)

### Required Azure Permissions
Your account needs these roles at subscription level:
- `Backup Contributor` - To create/manage vaults and backups
- `User Access Administrator` or `Owner` - For role assignments
- `Network Contributor` - For private endpoint testing (optional)

## Setup Test Environment

### Step 1: Install and Configure

```bash
# Navigate to project directory
cd backup_mcp

# Create and activate virtual environment
python -m venv venv

# Windows:
venv\Scripts\activate

# Linux/Mac:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### Step 2: Azure Authentication

```bash
# Login to Azure CLI
az login

# List your subscriptions
az account list --output table

# Set the subscription you want to test with
az account set --subscription "YOUR_SUBSCRIPTION_ID"

# Verify current subscription
az account show --output table
```

### Step 3: Configure Environment

```bash
# Copy environment template
copy .env.example .env  # Windows
# OR
cp .env.example .env    # Linux/Mac

# Edit .env file with your subscription details
```

Edit `.env`:
```env
# Your subscription ID
AZURE_SUBSCRIPTION_ID=00000000-0000-0000-0000-000000000000

# Get from: az account show --query tenantId -o tsv
AZURE_TENANT_ID=00000000-0000-0000-0000-000000000000

# Leave empty to use Azure CLI authentication
AZURE_CLIENT_ID=
AZURE_CLIENT_SECRET=

# Server settings
SERVER_HOST=0.0.0.0
SERVER_PORT=8000
DEFAULT_SUBSCRIPTION_ID=00000000-0000-0000-0000-000000000000
```

### Step 4: Verify Setup

```bash
# Run basic tests
python tests/test_basic.py
```

Expected output:
```
✅ All basic tests passed!
```

## Create Test Resources in Azure

### Option A: Using Azure Portal

1. **Create Resource Group**: `backup-mcp-test-rg`
2. **Create Test VM**: 
   - Name: `test-vm-backup`
   - Size: `Standard_B1s` (cheapest)
   - OS: Ubuntu 22.04 LTS
   - Location: `East US`
3. **Create Test Disk**:
   - Name: `test-disk-backup`
   - Size: 4 GiB
   - Type: Standard HDD
   - Location: `East US`

### Option B: Using Azure CLI

```bash
# Set variables
LOCATION="eastus"
RG_NAME="backup-mcp-test-rg"
VM_NAME="test-vm-backup"
DISK_NAME="test-disk-backup"

# Create resource group
az group create --name $RG_NAME --location $LOCATION

# Create VM (cheapest option)
az vm create \
  --resource-group $RG_NAME \
  --name $VM_NAME \
  --image Ubuntu2204 \
  --size Standard_B1s \
  --admin-username azureuser \
  --generate-ssh-keys \
  --public-ip-sku Standard

# Create test disk
az disk create \
  --resource-group $RG_NAME \
  --name $DISK_NAME \
  --size-gb 4 \
  --sku Standard_LRS \
  --location $LOCATION

# Get resource IDs (save these for testing)
VM_ID=$(az vm show -g $RG_NAME -n $VM_NAME --query id -o tsv)
DISK_ID=$(az disk show -g $RG_NAME -n $DISK_NAME --query id -o tsv)

echo "VM Resource ID: $VM_ID"
echo "Disk Resource ID: $DISK_ID"
```

## Testing Scenarios

### Test 1: Start the MCP Server

```bash
# Start the server
python -m src.server
```

Expected output:
```json
{"event": "Starting Azure Backup MCP Server", "version": "1.0.0", "subscriptions": 1, ...}
{"event": "Registering MCP tools...", ...}
{"event": "All MCP tools registered successfully", ...}
{"event": "MCP Server ready to accept connections", ...}
```

**✅ Success Criteria**: Server starts without errors and shows "ready to accept connections"

### Test 2: List Existing Vaults (Python Client)

Create `test_client.py`:

```python
"""Simple test client for MCP Server."""
import asyncio
from src.azure_clients.vault_client import AzureVaultClient
from src.config import settings

async def test_list_vaults():
    """Test listing vaults."""
    print("Testing: List Recovery Services Vaults")
    print("=" * 60)
    
    subscription_id = settings.get_default_subscription_id()
    client = AzureVaultClient(subscription_id)
    
    try:
        vaults = await client.list_recovery_services_vaults()
        print(f"✅ Found {len(vaults)} Recovery Services vault(s)")
        for vault in vaults:
            print(f"  - {vault['name']} in {vault['location']}")
            
        backup_vaults = await client.list_backup_vaults()
        print(f"✅ Found {len(backup_vaults)} Backup vault(s)")
        for vault in backup_vaults:
            print(f"  - {vault['name']} in {vault['location']}")
            
    except Exception as e:
        print(f"❌ Error: {e}")
        return False
    
    return True

if __name__ == "__main__":
    result = asyncio.run(test_list_vaults())
    exit(0 if result else 1)
```

Run:
```bash
python test_client.py
```

**✅ Success Criteria**: Lists vaults without errors (may be 0 if none exist yet)

### Test 3: Create Recovery Services Vault

Add to `test_client.py`:

```python
async def test_create_vault():
    """Test creating a Recovery Services vault."""
    print("\nTesting: Create Recovery Services Vault")
    print("=" * 60)
    
    subscription_id = settings.get_default_subscription_id()
    client = AzureVaultClient(subscription_id)
    
    try:
        vault = await client.create_recovery_services_vault(
            resource_group_name="backup-mcp-test-rg",
            vault_name="backup-mcp-test-vault",
            location="eastus",
            sku="Standard",
            enable_system_identity=True,
        )
        
        print(f"✅ Created vault: {vault['name']}")
        print(f"   Principal ID: {vault['identity']['principal_id']}")
        return vault
        
    except Exception as e:
        print(f"❌ Error: {e}")
        return None

# Run both tests
async def run_tests():
    await test_list_vaults()
    vault = await test_create_vault()
    if vault:
        print(f"\n🎉 Vault created successfully!")
        print(f"   Use this vault for VM backup testing")

asyncio.run(run_tests())
```

**✅ Success Criteria**: 
- Vault created successfully
- Managed identity enabled with principal ID returned

### Test 4: Create Backup Vault for Disk Backup

```python
async def test_create_backup_vault():
    """Test creating a Backup vault for disk backup."""
    print("\nTesting: Create Backup Vault")
    print("=" * 60)
    
    subscription_id = settings.get_default_subscription_id()
    client = AzureVaultClient(subscription_id)
    
    try:
        vault = await client.create_backup_vault(
            resource_group_name="backup-mcp-test-rg",
            vault_name="backup-mcp-disk-vault",
            location="eastus",
            storage_redundancy="LocallyRedundant",
            enable_system_identity=True,
        )
        
        print(f"✅ Created backup vault: {vault['name']}")
        print(f"   Principal ID: {vault['identity']['principal_id']}")
        return vault
        
    except Exception as e:
        print(f"❌ Error: {e}")
        return None
```

**✅ Success Criteria**: Backup vault created with managed identity

### Test 5: Create Backup Policies

```python
async def test_create_policies():
    """Test creating backup policies."""
    print("\nTesting: Create Backup Policies")
    print("=" * 60)
    
    subscription_id = settings.get_default_subscription_id()
    from src.azure_clients.backup_client import AzureBackupClient
    
    client = AzureBackupClient(subscription_id)
    
    # Create VM policy
    try:
        vm_policy = await client.create_vm_backup_policy(
            resource_group_name="backup-mcp-test-rg",
            vault_name="backup-mcp-test-vault",
            policy_name="DailyVMPolicy",
            schedule_time="02:00",
            retention_daily_count=7,
            retention_weekly_count=4,
        )
        print(f"✅ Created VM policy: {vm_policy['name']}")
    except Exception as e:
        print(f"❌ VM policy error: {e}")
    
    # Create disk policy
    try:
        disk_policy = await client.create_disk_backup_policy(
            resource_group_name="backup-mcp-test-rg",
            vault_name="backup-mcp-disk-vault",
            policy_name="HourlyDiskPolicy",
            backup_frequency_hours=4,
            retention_days=7,
        )
        print(f"✅ Created disk policy: {disk_policy['name']}")
    except Exception as e:
        print(f"❌ Disk policy error: {e}")
```

**✅ Success Criteria**: Both policies created successfully

### Test 6: Enable VM Backup

```python
async def test_enable_vm_backup():
    """Test enabling VM backup."""
    print("\nTesting: Enable VM Backup")
    print("=" * 60)
    
    subscription_id = settings.get_default_subscription_id()
    from src.azure_clients.backup_client import AzureBackupClient
    
    # Replace with your VM resource ID from earlier
    VM_ID = "/subscriptions/{sub}/resourceGroups/backup-mcp-test-rg/providers/Microsoft.Compute/virtualMachines/test-vm-backup"
    
    client = AzureBackupClient(subscription_id)
    
    try:
        result = await client.enable_vm_backup(
            resource_group_name="backup-mcp-test-rg",
            vault_name="backup-mcp-test-vault",
            vm_resource_id=VM_ID,
            policy_id=f"/subscriptions/{subscription_id}/resourceGroups/backup-mcp-test-rg/providers/Microsoft.RecoveryServices/vaults/backup-mcp-test-vault/backupPolicies/DailyVMPolicy",
        )
        
        print(f"✅ VM backup enabled")
        print(f"   Protected item: {result['protected_item_name']}")
        print(f"   Status: {result['status']}")
        
    except Exception as e:
        print(f"❌ Error: {e}")
```

**✅ Success Criteria**: VM backup configuration initiated

### Test 7: Enable Disk Backup with Auto-Role Assignment

```python
async def test_enable_disk_backup():
    """Test enabling disk backup with prerequisite checks."""
    print("\nTesting: Enable Disk Backup (with auto-role assignment)")
    print("=" * 60)
    
    subscription_id = settings.get_default_subscription_id()
    
    # Replace with your disk resource ID
    DISK_ID = "/subscriptions/{sub}/resourceGroups/backup-mcp-test-rg/providers/Microsoft.Compute/disks/test-disk-backup"
    
    from src.tools.backup_tools import enable_disk_backup
    
    try:
        result = await enable_disk_backup(
            subscription_id=subscription_id,
            vault_name="backup-mcp-disk-vault",
            vault_resource_group="backup-mcp-test-rg",
            disk_resource_id=DISK_ID,
            policy_name="HourlyDiskPolicy",
            snapshot_resource_group_name="disk-snapshots-rg",
            auto_create_snapshot_rg=True,
            auto_assign_roles=True,
        )
        
        if "requires_consent" in result:
            print("⚠️  Consent required:")
            print(result["consent_proposal"])
            print("\n   After reviewing, call the function again to proceed")
        else:
            print(f"✅ Disk backup enabled")
            print(f"   Backup instance: {result.get('backup_instance_name')}")
            
    except Exception as e:
        print(f"❌ Error: {e}")
```

**✅ Success Criteria**: 
- If resources/roles needed: Consent proposal generated
- If prerequisites met: Disk backup configuration initiated

### Test 8: Trigger On-Demand Backup

```python
async def test_trigger_backup():
    """Test triggering on-demand backup."""
    print("\nTesting: Trigger On-Demand VM Backup")
    print("=" * 60)
    
    subscription_id = settings.get_default_subscription_id()
    from src.azure_clients.backup_client import AzureBackupClient
    
    client = AzureBackupClient(subscription_id)
    
    # You need the protected item name from Test 6
    PROTECTED_ITEM_NAME = "VM;iaasvmcontainerv2;backup-mcp-test-rg;test-vm-backup"
    
    try:
        result = await client.trigger_backup(
            resource_group_name="backup-mcp-test-rg",
            vault_name="backup-mcp-test-vault",
            vault_type="recovery_services",
            protected_item_name=PROTECTED_ITEM_NAME,
            retention_days=7,
        )
        
        print(f"✅ Backup triggered")
        print(f"   Status: {result['status']}")
        print(f"   Retention until: {result.get('retention_until')}")
        
    except Exception as e:
        print(f"❌ Error: {e}")
```

**✅ Success Criteria**: Backup job initiated successfully

### Test 9: Monitor Backup Job

```python
async def test_monitor_job():
    """Test job monitoring."""
    print("\nTesting: Monitor Backup Jobs")
    print("=" * 60)
    
    subscription_id = settings.get_default_subscription_id()
    from src.azure_clients.job_client import AzureJobClient
    
    client = AzureJobClient(subscription_id)
    
    try:
        # List all jobs
        jobs = await client.list_jobs(
            resource_group_name="backup-mcp-test-rg",
            vault_name="backup-mcp-test-vault",
            vault_type="recovery_services",
        )
        
        print(f"✅ Found {len(jobs)} job(s)")
        
        for job in jobs[:5]:  # Show first 5
            print(f"\n   Job: {job['name']}")
            print(f"   Status: {job['properties']['status']}")
            print(f"   Operation: {job['properties']['operation']}")
            print(f"   Start time: {job['properties']['start_time']}")
            
            # Get detailed status
            if job['name']:
                details = await client.get_job_details(
                    resource_group_name="backup-mcp-test-rg",
                    vault_name="backup-mcp-test-vault",
                    job_name=job['name'],
                    vault_type="recovery_services",
                )
                print(f"   Progress: {details.get('percent_complete', 'N/A')}%")
                
    except Exception as e:
        print(f"❌ Error: {e}")
```

**✅ Success Criteria**: Jobs listed with current status

### Test 10: Error Diagnosis

```python
async def test_diagnose_errors():
    """Test error diagnosis for failed jobs."""
    print("\nTesting: Diagnose Job Errors")
    print("=" * 60)
    
    subscription_id = settings.get_default_subscription_id()
    from src.tools.monitoring_tools import diagnose_job_errors
    
    # Replace with a failed job ID from Test 9
    FAILED_JOB_ID = "00000000-0000-0000-0000-000000000000"
    
    try:
        result = await diagnose_job_errors(
            subscription_id=subscription_id,
            vault_name="backup-mcp-test-vault",
            resource_group="backup-mcp-test-rg",
            job_name=FAILED_JOB_ID,
            vault_type="recovery_services",
        )
        
        if "diagnostics" in result:
            print(f"✅ Error diagnosis completed")
            for diag in result["diagnostics"]:
                print(f"\n   Error: {diag['error_code']}")
                print(f"   Message: {diag['error_message']}")
                if "fix_proposal" in diag:
                    print(f"   Fix: {diag['fix_proposal']}")
                    
    except Exception as e:
        print(f"❌ Error: {e}")
```

**✅ Success Criteria**: Error analysis with fix proposals generated

### Test 11: List Recovery Points

```python
async def test_list_recovery_points():
    """Test listing recovery points."""
    print("\nTesting: List Recovery Points")
    print("=" * 60)
    
    subscription_id = settings.get_default_subscription_id()
    from src.azure_clients.restore_client import AzureRestoreClient
    
    client = AzureRestoreClient(subscription_id)
    
    PROTECTED_ITEM_NAME = "VM;iaasvmcontainerv2;backup-mcp-test-rg;test-vm-backup"
    
    try:
        points = await client.list_recovery_points(
            resource_group_name="backup-mcp-test-rg",
            vault_name="backup-mcp-test-vault",
            protected_item_name=PROTECTED_ITEM_NAME,
            vault_type="recovery_services",
        )
        
        print(f"✅ Found {len(points)} recovery point(s)")
        
        for point in points[:5]:  # Show first 5
            print(f"\n   Point ID: {point['name']}")
            print(f"   Time: {point['properties']['recovery_point_time']}")
            print(f"   Type: {point['properties']['recovery_point_type']}")
            
    except Exception as e:
        print(f"❌ Error: {e}")
```

**✅ Success Criteria**: Recovery points listed (after successful backup)

### Test 12: Role Assignment

```python
async def test_role_assignment():
    """Test role assignment to vault identity."""
    print("\nTesting: Role Assignment")
    print("=" * 60)
    
    subscription_id = settings.get_default_subscription_id()
    from src.tools.identity_tools import assign_role_to_vault
    
    # Assign Reader role at subscription level (safe test)
    try:
        result = await assign_role_to_vault(
            subscription_id=subscription_id,
            vault_name="backup-mcp-test-vault",
            vault_resource_group="backup-mcp-test-rg",
            vault_type="recovery_services",
            target_scope=f"/subscriptions/{subscription_id}",
            role_name="Reader",
        )
        
        if "status" in result and result["status"] == "already_exists":
            print(f"✅ Role already assigned")
        elif "id" in result:
            print(f"✅ Role assigned successfully")
            print(f"   Assignment ID: {result['id']}")
            
    except Exception as e:
        print(f"❌ Error: {e}")
```

**✅ Success Criteria**: Role assigned or already exists

## Complete Test Script

Save as `run_all_tests.py`:

```python
"""Complete test suite for Azure Backup MCP Server."""
import asyncio
from src.config import settings

# Import all test functions defined above
# ... (copy all test functions here)

async def run_all_tests():
    """Run all tests in sequence."""
    print("=" * 80)
    print("Azure Backup MCP Server - Complete Test Suite")
    print("=" * 80)
    
    tests = [
        ("List Vaults", test_list_vaults),
        ("Create Recovery Services Vault", test_create_vault),
        ("Create Backup Vault", test_create_backup_vault),
        ("Create Policies", test_create_policies),
        ("Enable VM Backup", test_enable_vm_backup),
        ("Enable Disk Backup", test_enable_disk_backup),
        ("Trigger Backup", test_trigger_backup),
        ("Monitor Jobs", test_monitor_job),
        ("List Recovery Points", test_list_recovery_points),
        ("Role Assignment", test_role_assignment),
    ]
    
    results = []
    
    for test_name, test_func in tests:
        print(f"\n{'=' * 80}")
        print(f"Running: {test_name}")
        print(f"{'=' * 80}")
        
        try:
            result = await test_func()
            results.append((test_name, True))
            print(f"\n✅ {test_name} - PASSED")
        except Exception as e:
            results.append((test_name, False))
            print(f"\n❌ {test_name} - FAILED: {e}")
        
        # Wait between tests
        await asyncio.sleep(2)
    
    # Summary
    print(f"\n\n{'=' * 80}")
    print("TEST SUMMARY")
    print(f"{'=' * 80}")
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for test_name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status} - {test_name}")
    
    print(f"\n{passed}/{total} tests passed")
    
    return passed == total

if __name__ == "__main__":
    success = asyncio.run(run_all_tests())
    exit(0 if success else 1)
```

## Cleanup After Testing

### Remove Test Resources

```bash
# Delete resource group (removes all test resources)
az group delete --name backup-mcp-test-rg --yes --no-wait

# This will delete:
# - Test VM
# - Test Disk
# - Backup vaults (after 14-day soft delete period)
# - Snapshot resource groups
# - Network resources

# Note: Vaults go into soft-delete state for 14 days
# You can force delete if needed:
az backup vault delete \
  --name backup-mcp-test-vault \
  --resource-group backup-mcp-test-rg \
  --force \
  --yes
```

## Troubleshooting

### Issue: "Vault soft-deleted, cannot reuse name"

**Solution**: Wait 14 days or use a different vault name

### Issue: "Permission denied" on role assignment

**Solution**: Ensure your account has `User Access Administrator` or `Owner` role

### Issue: "VM backup failed - VM not running"

**Solution**: Start the VM before triggering backup:
```bash
az vm start -g backup-mcp-test-rg -n test-vm-backup
```

### Issue: "Disk backup failed - missing permissions"

**Solution**: The tool should auto-assign roles. Check consent proposal and approve.

## Cost Estimation

Running these tests will incur minimal Azure costs:

| Resource | Estimated Cost (per day) |
|----------|--------------------------|
| B1s VM | ~$0.50 |
| 4GB Disk | ~$0.01 |
| Recovery Services Vault | Free (up to 50 instances) |
| Backup Storage (first 500GB) | Free |
| **Total** | **~$0.51/day** |

**Recommendation**: Delete resources immediately after testing to minimize costs.

## Expected Timeline

- Setup: 15-30 minutes
- Creating resources: 10 minutes
- Running tests: 30-45 minutes (includes backup job wait time)
- Cleanup: 5 minutes

**Total: ~1.5-2 hours**

## Success Indicators

After completing all tests, you should have:

✅ MCP Server running without errors  
✅ Two vaults created (Recovery Services + Backup)  
✅ VM and Disk backup configured  
✅ At least one successful backup job  
✅ Recovery points available  
✅ Role assignments working  
✅ Error diagnosis providing fix proposals  

## Next Steps

1. **Test with your production resources** (carefully!)
2. **Integrate with your MCP client** application
3. **Set up monitoring** for the server
4. **Configure alerting** for backup failures
5. **Document your backup policies**

---

**Need Help?**
- Check server logs for detailed error information
- Review Azure Activity Log for API call details
- Verify RBAC permissions in Azure Portal
- Check PROJECT_STATUS.md for implementation details
