"""Comprehensive Azure Backup MCP Server Test Suite."""
import asyncio
import sys
import os
from datetime import datetime
import json

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.azure_clients.vault_client import AzureVaultClient
from src.azure_clients.resource_client import AzureResourceClient
from src.azure_clients.backup_client import AzureBackupClient
from src.azure_clients.rbac_client import AzureRBACClient
from src.azure_clients.network_client import AzureNetworkClient
from src.azure_clients.job_client import AzureJobClient
from src.config import settings


class TestResult:
    def __init__(self, name, category):
        self.name = name
        self.category = category
        self.status = "NOT_RUN"
        self.message = ""
        self.error = None
        self.duration = 0
        self.details = {}
    
    def pass_test(self, message, details=None):
        self.status = "PASSED"
        self.message = message
        self.details = details or {}
    
    def fail_test(self, message, error=None):
        self.status = "FAILED"
        self.message = message
        self.error = str(error) if error else None
    
    def skip_test(self, reason):
        self.status = "SKIPPED"
        self.message = reason


class TestRunner:
    def __init__(self):
        self.results = []
        self.subscription_id = settings.get_default_subscription_id()
        self.test_rg_name = "mcp-test-rg"
        self.test_vault_name = f"mcp-test-vault-{datetime.now().strftime('%m%d%H%M')}"
        self.test_backup_vault_name = f"mcp-bkp-vault-{datetime.now().strftime('%m%d%H%M')}"
        
    async def run_all_tests(self):
        """Run all test suites."""
        print("=" * 80)
        print("AZURE BACKUP MCP SERVER - COMPREHENSIVE TEST SUITE")
        print("=" * 80)
        print(f"Start Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"Subscription: {self.subscription_id}")
        print(f"Tenant: {settings.azure_tenant_id}")
        print("=" * 80)
        
        # Test suites
        await self.test_connectivity()
        await self.test_vault_operations()
        await self.test_policy_operations()
        await self.test_rbac_operations()
        await self.test_backup_operations()
        await self.test_monitoring_operations()
        await self.test_network_operations()
        
        # Cleanup
        await self.cleanup_test_resources()
        
        # Generate report
        self.generate_report()
    
    async def test_connectivity(self):
        """Test Azure connectivity and authentication."""
        print("\n" + "=" * 80)
        print("CATEGORY 1: CONNECTIVITY & AUTHENTICATION")
        print("=" * 80)
        
        # Test 1: List Resource Groups
        result = TestResult("List Resource Groups", "Connectivity")
        try:
            start = datetime.now()
            client = AzureResourceClient(self.subscription_id)
            rgs = await client.list_resource_groups()
            result.duration = (datetime.now() - start).total_seconds()
            result.pass_test(f"Found {len(rgs)} resource groups", {"count": len(rgs), "groups": [rg['name'] for rg in rgs[:5]]})
            print(f"[PASS] {result.name}: {result.message}")
        except Exception as e:
            result.fail_test(f"Failed to list resource groups", e)
            print(f"❌ {result.name}: {result.message}")
        self.results.append(result)
        
        # Test 2: List Recovery Services Vaults
        result = TestResult("List Recovery Services Vaults", "Connectivity")
        try:
            start = datetime.now()
            client = AzureVaultClient(self.subscription_id)
            vaults = await client.list_recovery_services_vaults()
            result.duration = (datetime.now() - start).total_seconds()
            result.pass_test(f"Found {len(vaults)} vaults", {"count": len(vaults), "vaults": [v['name'] for v in vaults]})
            print(f"✅ {result.name}: {result.message}")
        except Exception as e:
            result.fail_test(f"Failed to list vaults", e)
            print(f"❌ {result.name}: {result.message}")
        self.results.append(result)
        
        # Test 3: List Backup Vaults
        result = TestResult("List Backup Vaults", "Connectivity")
        try:
            start = datetime.now()
            client = AzureVaultClient(self.subscription_id)
            vaults = await client.list_backup_vaults()
            result.duration = (datetime.now() - start).total_seconds()
            result.pass_test(f"Found {len(vaults)} backup vaults", {"count": len(vaults)})
            print(f"✅ {result.name}: {result.message}")
        except Exception as e:
            result.fail_test(f"Failed to list backup vaults", e)
            print(f"❌ {result.name}: {result.message}")
        self.results.append(result)
    
    async def test_vault_operations(self):
        """Test vault creation and management."""
        print("\n" + "=" * 80)
        print("CATEGORY 2: VAULT OPERATIONS")
        print("=" * 80)
        
        # Test 4: Create Test Resource Group
        result = TestResult("Create Test Resource Group", "Vault Operations")
        try:
            start = datetime.now()
            client = AzureResourceClient(self.subscription_id)
            
            exists = await client.check_resource_group_exists(self.test_rg_name)
            if exists:
                result.pass_test(f"Resource group already exists", {"name": self.test_rg_name})
                print(f"✅ {result.name}: {result.message}")
            else:
                rg = await client.create_resource_group(
                    self.test_rg_name,
                    "eastus",
                    {"purpose": "mcp-testing", "created": datetime.now().isoformat()}
                )
                result.duration = (datetime.now() - start).total_seconds()
                result.pass_test(f"Created resource group: {self.test_rg_name}", rg)
                print(f"✅ {result.name}: {result.message}")
        except Exception as e:
            result.fail_test(f"Failed to create resource group", e)
            print(f"❌ {result.name}: {result.message}")
        self.results.append(result)
        
        # Test 5: Create Recovery Services Vault
        result = TestResult("Create Recovery Services Vault", "Vault Operations")
        try:
            start = datetime.now()
            client = AzureVaultClient(self.subscription_id)
            vault = await client.create_recovery_services_vault(
                self.test_rg_name,
                self.test_vault_name,
                "eastus",
                "Standard",
                True,
                {"purpose": "mcp-testing"}
            )
            result.duration = (datetime.now() - start).total_seconds()
            result.pass_test(f"Created vault: {self.test_vault_name}", vault)
            print(f"✅ {result.name}: {result.message}")
        except Exception as e:
            result.fail_test(f"Failed to create vault", e)
            print(f"❌ {result.name}: {result.message}")
        self.results.append(result)
        
        # Test 6: Get Vault Identity
        result = TestResult("Get Vault Managed Identity", "Vault Operations")
        try:
            start = datetime.now()
            await asyncio.sleep(10)  # Wait for vault to provision
            client = AzureVaultClient(self.subscription_id)
            principal_id = await client.get_vault_identity(
                self.test_rg_name,
                self.test_vault_name,
                "recovery_services"
            )
            result.duration = (datetime.now() - start).total_seconds()
            if principal_id:
                result.pass_test(f"Vault has identity: {principal_id}", {"principal_id": principal_id})
                print(f"✅ {result.name}: {result.message}")
            else:
                result.fail_test("Vault does not have managed identity")
                print(f"❌ {result.name}: {result.message}")
        except Exception as e:
            result.fail_test(f"Failed to get vault identity", e)
            print(f"❌ {result.name}: {result.message}")
        self.results.append(result)
        
        # Test 7: Create Backup Vault
        result = TestResult("Create Backup Vault", "Vault Operations")
        try:
            start = datetime.now()
            client = AzureVaultClient(self.subscription_id)
            vault = await client.create_backup_vault(
                self.test_rg_name,
                self.test_backup_vault_name,
                "eastus",
                "LocallyRedundant",
                True,
                {"purpose": "mcp-testing"}
            )
            result.duration = (datetime.now() - start).total_seconds()
            result.pass_test(f"Created backup vault: {self.test_backup_vault_name}", vault)
            print(f"✅ {result.name}: {result.message}")
        except Exception as e:
            result.fail_test(f"Failed to create backup vault", e)
            print(f"❌ {result.name}: {result.message}")
        self.results.append(result)
    
    async def test_policy_operations(self):
        """Test backup policy creation."""
        print("\n" + "=" * 80)
        print("CATEGORY 3: POLICY OPERATIONS")
        print("=" * 80)
        
        # Test 8: Create VM Backup Policy
        result = TestResult("Create VM Backup Policy", "Policy Operations")
        try:
            start = datetime.now()
            await asyncio.sleep(5)  # Wait for vault
            client = AzureBackupClient(self.subscription_id)
            policy = await client.create_vm_backup_policy(
                self.test_rg_name,
                self.test_vault_name,
                "TestDailyPolicy",
                "02:00",
                "Daily",
                7,
                4,
                2
            )
            result.duration = (datetime.now() - start).total_seconds()
            result.pass_test(f"Created VM policy: TestDailyPolicy", policy)
            print(f"✅ {result.name}: {result.message}")
        except Exception as e:
            result.fail_test(f"Failed to create VM policy", e)
            print(f"❌ {result.name}: {result.message}")
        self.results.append(result)
        
        # Test 9: Create Disk Backup Policy
        result = TestResult("Create Disk Backup Policy", "Policy Operations")
        try:
            start = datetime.now()
            await asyncio.sleep(5)  # Wait for backup vault
            client = AzureBackupClient(self.subscription_id)
            policy = await client.create_disk_backup_policy(
                self.test_rg_name,
                self.test_backup_vault_name,
                "TestHourlyPolicy",
                4,
                7
            )
            result.duration = (datetime.now() - start).total_seconds()
            result.pass_test(f"Created disk policy: TestHourlyPolicy", policy)
            print(f"✅ {result.name}: {result.message}")
        except Exception as e:
            result.fail_test(f"Failed to create disk policy", e)
            print(f"❌ {result.name}: {result.message}")
        self.results.append(result)
        
        # Test 10: List Policies
        result = TestResult("List Backup Policies", "Policy Operations")
        try:
            start = datetime.now()
            client = AzureBackupClient(self.subscription_id)
            policies = await client.list_backup_policies(
                self.test_rg_name,
                self.test_vault_name,
                "recovery_services"
            )
            result.duration = (datetime.now() - start).total_seconds()
            result.pass_test(f"Found {len(policies)} policies", {"count": len(policies), "policies": [p['name'] for p in policies]})
            print(f"✅ {result.name}: {result.message}")
        except Exception as e:
            result.fail_test(f"Failed to list policies", e)
            print(f"❌ {result.name}: {result.message}")
        self.results.append(result)
    
    async def test_rbac_operations(self):
        """Test RBAC and role assignment operations."""
        print("\n" + "=" * 80)
        print("CATEGORY 4: RBAC OPERATIONS")
        print("=" * 80)
        
        # Test 11: List Role Assignments
        result = TestResult("List Vault Role Assignments", "RBAC Operations")
        try:
            start = datetime.now()
            client = AzureVaultClient(self.subscription_id)
            principal_id = await client.get_vault_identity(
                self.test_rg_name,
                self.test_vault_name,
                "recovery_services"
            )
            
            if principal_id:
                rbac_client = AzureRBACClient(self.subscription_id)
                scope = f"/subscriptions/{self.subscription_id}"
                assignments = await rbac_client.list_role_assignments(scope, principal_id)
                result.duration = (datetime.now() - start).total_seconds()
                result.pass_test(f"Found {len(assignments)} role assignments", {"count": len(assignments)})
                print(f"✅ {result.name}: {result.message}")
            else:
                result.skip_test("Vault has no managed identity")
                print(f"⚠️  {result.name}: {result.message}")
        except Exception as e:
            result.fail_test(f"Failed to list role assignments", e)
            print(f"❌ {result.name}: {result.message}")
        self.results.append(result)
        
        # Test 12: Assign Reader Role
        result = TestResult("Assign Reader Role to Vault", "RBAC Operations")
        try:
            start = datetime.now()
            client = AzureVaultClient(self.subscription_id)
            principal_id = await client.get_vault_identity(
                self.test_rg_name,
                self.test_vault_name,
                "recovery_services"
            )
            
            if principal_id:
                rbac_client = AzureRBACClient(self.subscription_id)
                scope = f"/subscriptions/{self.subscription_id}/resourceGroups/{self.test_rg_name}"
                assignment = await rbac_client.create_role_assignment(
                    scope,
                    principal_id,
                    "Reader",
                    "ServicePrincipal"
                )
                result.duration = (datetime.now() - start).total_seconds()
                result.pass_test(f"Role assignment created/verified", assignment)
                print(f"✅ {result.name}: {result.message}")
            else:
                result.skip_test("Vault has no managed identity")
                print(f"⚠️  {result.name}: {result.message}")
        except Exception as e:
            result.fail_test(f"Failed to assign role", e)
            print(f"❌ {result.name}: {result.message}")
        self.results.append(result)
    
    async def test_backup_operations(self):
        """Test backup operations."""
        print("\n" + "=" * 80)
        print("CATEGORY 5: BACKUP OPERATIONS")
        print("=" * 80)
        
        # Test 13: List Protected Items (VMs)
        result = TestResult("List Protected VMs", "Backup Operations")
        try:
            start = datetime.now()
            client = AzureBackupClient(self.subscription_id)
            items = await client.list_protected_items(
                self.test_rg_name,
                self.test_vault_name,
                "recovery_services",
                "backupManagementType eq 'AzureIaasVM'"
            )
            result.duration = (datetime.now() - start).total_seconds()
            result.pass_test(f"Found {len(items)} protected VMs", {"count": len(items)})
            print(f"✅ {result.name}: {result.message}")
        except Exception as e:
            result.fail_test(f"Failed to list protected VMs", e)
            print(f"❌ {result.name}: {result.message}")
        self.results.append(result)
        
        # Test 14: List Protected Items (Disks)
        result = TestResult("List Protected Disks", "Backup Operations")
        try:
            start = datetime.now()
            client = AzureBackupClient(self.subscription_id)
            items = await client.list_protected_items(
                self.test_rg_name,
                self.test_backup_vault_name,
                "backup"
            )
            result.duration = (datetime.now() - start).total_seconds()
            result.pass_test(f"Found {len(items)} protected disks", {"count": len(items)})
            print(f"✅ {result.name}: {result.message}")
        except Exception as e:
            result.fail_test(f"Failed to list protected disks", e)
            print(f"❌ {result.name}: {result.message}")
        self.results.append(result)
    
    async def test_monitoring_operations(self):
        """Test monitoring and job operations."""
        print("\n" + "=" * 80)
        print("CATEGORY 6: MONITORING OPERATIONS")
        print("=" * 80)
        
        # Test 15: List Backup Jobs
        result = TestResult("List Backup Jobs", "Monitoring Operations")
        try:
            start = datetime.now()
            client = AzureJobClient(self.subscription_id)
            jobs = await client.list_jobs(
                self.test_rg_name,
                self.test_vault_name,
                "recovery_services"
            )
            result.duration = (datetime.now() - start).total_seconds()
            result.pass_test(f"Found {len(jobs)} backup jobs", {"count": len(jobs)})
            print(f"✅ {result.name}: {result.message}")
        except Exception as e:
            result.fail_test(f"Failed to list jobs", e)
            print(f"❌ {result.name}: {result.message}")
        self.results.append(result)
    
    async def test_network_operations(self):
        """Test network operations."""
        print("\n" + "=" * 80)
        print("CATEGORY 7: NETWORK OPERATIONS")
        print("=" * 80)
        
        # Test 16: List Private DNS Zones
        result = TestResult("List Private DNS Zones", "Network Operations")
        try:
            start = datetime.now()
            client = AzureNetworkClient(self.subscription_id)
            zones = await client.list_private_dns_zones()
            result.duration = (datetime.now() - start).total_seconds()
            result.pass_test(f"Found {len(zones)} DNS zones", {"count": len(zones)})
            print(f"✅ {result.name}: {result.message}")
        except Exception as e:
            result.fail_test(f"Failed to list DNS zones", e)
            print(f"❌ {result.name}: {result.message}")
        self.results.append(result)
        
        # Test 17: List Private Endpoints
        result = TestResult("List Private Endpoints", "Network Operations")
        try:
            start = datetime.now()
            client = AzureNetworkClient(self.subscription_id)
            endpoints = await client.list_private_endpoints()
            result.duration = (datetime.now() - start).total_seconds()
            result.pass_test(f"Found {len(endpoints)} private endpoints", {"count": len(endpoints)})
            print(f"✅ {result.name}: {result.message}")
        except Exception as e:
            result.fail_test(f"Failed to list private endpoints", e)
            print(f"❌ {result.name}: {result.message}")
        self.results.append(result)
    
    async def cleanup_test_resources(self):
        """Clean up test resources."""
        print("\n" + "=" * 80)
        print("CLEANUP OPERATIONS")
        print("=" * 80)
        
        print(f"\n📝 Test resources created:")
        print(f"   - Resource Group: {self.test_rg_name}")
        print(f"   - Recovery Services Vault: {self.test_vault_name}")
        print(f"   - Backup Vault: {self.test_backup_vault_name}")
        print(f"\n⚠️  Note: Resources left in place for manual review.")
        print(f"   To delete, run: az group delete --name {self.test_rg_name} --yes")
    
    def generate_report(self):
        """Generate test report."""
        print("\n\n" + "=" * 80)
        print("TEST EXECUTION REPORT")
        print("=" * 80)
        print(f"End Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"Subscription: {self.subscription_id}")
        
        # Count results by status
        passed = sum(1 for r in self.results if r.status == "PASSED")
        failed = sum(1 for r in self.results if r.status == "FAILED")
        skipped = sum(1 for r in self.results if r.status == "SKIPPED")
        total = len(self.results)
        
        print("\n" + "=" * 80)
        print("SUMMARY")
        print("=" * 80)
        print(f"Total Tests: {total}")
        print(f"✅ Passed: {passed}")
        print(f"❌ Failed: {failed}")
        print(f"⚠️  Skipped: {skipped}")
        print(f"Success Rate: {(passed/total*100):.1f}%")
        
        # Results by category
        print("\n" + "=" * 80)
        print("RESULTS BY CATEGORY")
        print("=" * 80)
        
        categories = {}
        for result in self.results:
            if result.category not in categories:
                categories[result.category] = {"passed": 0, "failed": 0, "skipped": 0}
            
            if result.status == "PASSED":
                categories[result.category]["passed"] += 1
            elif result.status == "FAILED":
                categories[result.category]["failed"] += 1
            else:
                categories[result.category]["skipped"] += 1
        
        for category, counts in categories.items():
            total_cat = sum(counts.values())
            print(f"\n{category}:")
            print(f"  ✅ Passed: {counts['passed']}/{total_cat}")
            print(f"  ❌ Failed: {counts['failed']}/{total_cat}")
            print(f"  ⚠️  Skipped: {counts['skipped']}/{total_cat}")
        
        # Detailed results
        print("\n" + "=" * 80)
        print("DETAILED RESULTS")
        print("=" * 80)
        
        for result in self.results:
            status_icon = "✅" if result.status == "PASSED" else "❌" if result.status == "FAILED" else "⚠️"
            print(f"\n{status_icon} {result.name}")
            print(f"   Category: {result.category}")
            print(f"   Status: {result.status}")
            print(f"   Duration: {result.duration:.2f}s")
            print(f"   Message: {result.message}")
            if result.error:
                print(f"   Error: {result.error}")
        
        # Failed tests
        if failed > 0:
            print("\n" + "=" * 80)
            print("FAILED TESTS DETAILS")
            print("=" * 80)
            for result in self.results:
                if result.status == "FAILED":
                    print(f"\n❌ {result.name}")
                    print(f"   {result.message}")
                    if result.error:
                        print(f"   Error: {result.error}")
        
        # Save report to file
        report_file = f"test_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(report_file, 'w') as f:
            report_data = {
                "timestamp": datetime.now().isoformat(),
                "subscription": self.subscription_id,
                "summary": {
                    "total": total,
                    "passed": passed,
                    "failed": failed,
                    "skipped": skipped,
                    "success_rate": f"{(passed/total*100):.1f}%"
                },
                "results": [
                    {
                        "name": r.name,
                        "category": r.category,
                        "status": r.status,
                        "message": r.message,
                        "duration": r.duration,
                        "error": r.error,
                        "details": r.details
                    }
                    for r in self.results
                ]
            }
            json.dump(report_data, f, indent=2)
        
        print(f"\n📄 Full report saved to: {report_file}")
        
        print("\n" + "=" * 80)
        if failed == 0:
            print("🎉 ALL TESTS PASSED!")
        else:
            print(f"⚠️  {failed} TEST(S) FAILED - Review details above")
        print("=" * 80)


async def main():
    """Run comprehensive tests."""
    runner = TestRunner()
    await runner.run_all_tests()


if __name__ == "__main__":
    asyncio.run(main())
