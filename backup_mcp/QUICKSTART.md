# Quick Start Guide

## Prerequisites

Before running the Azure Backup MCP Server, ensure you have:

1. **Python 3.11+** installed
2. **Azure subscription** with appropriate permissions
3. **Azure CLI** installed (for local authentication)

## Installation

```bash
# Clone the repository
cd backup_mcp

# Create virtual environment
python -m venv venv

# Activate virtual environment
# On Windows:
venv\Scripts\activate
# On Linux/Mac:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

## Configuration

### Option 1: Azure CLI Authentication (Recommended for Development)

```bash
# Login to Azure
az login

# Set default subscription
az account set --subscription "your-subscription-id"

# Copy environment template
copy .env.example .env

# Edit .env and set:
AZURE_SUBSCRIPTION_ID=your-subscription-id
AZURE_TENANT_ID=your-tenant-id
```

### Option 2: Service Principal Authentication (Recommended for Production)

```bash
# Create service principal
az ad sp create-for-rbac --name "azure-backup-mcp" --role "Backup Contributor" --scopes /subscriptions/your-subscription-id

# Copy the output credentials to .env:
AZURE_SUBSCRIPTION_ID=your-subscription-id
AZURE_TENANT_ID=your-tenant-id
AZURE_CLIENT_ID=service-principal-app-id
AZURE_CLIENT_SECRET=service-principal-password
```

## Testing the Setup

```bash
# Run basic tests
python tests/test_basic.py
```

Expected output:
```
============================================================
Azure Backup MCP Server - Basic Tests
============================================================
Testing imports...
✓ Config module loaded
✓ Auth module loaded
✓ Validators module loaded
✓ Consent manager module loaded
✓ Error handler module loaded

✅ All core modules imported successfully!
...
============================================================
✅ All basic tests passed!
============================================================
```

## Running the Server

```bash
# Start the MCP server
python -m src.server
```

You should see output similar to:
```json
{"event": "Starting Azure Backup MCP Server", "version": "1.0.0", "subscriptions": 1, "timestamp": "2024-01-15T10:30:00Z"}
{"event": "Server configuration", "subscription_ids": ["..."], "timestamp": "2024-01-15T10:30:00Z"}
{"event": "Registering MCP tools...", "timestamp": "2024-01-15T10:30:00Z"}
{"event": "All MCP tools registered successfully", "timestamp": "2024-01-15T10:30:00Z"}
{"event": "MCP Server ready to accept connections", "timestamp": "2024-01-15T10:30:00Z"}
```

## Using the Server

### Example: List Recovery Services Vaults

```python
# Using MCP client (pseudocode)
result = mcp_client.call_tool("list_recovery_services_vaults", {
    "subscription_ids": ["your-subscription-id"]
})
```

### Example: Enable VM Backup

```python
# Using MCP client (pseudocode)
result = mcp_client.call_tool("enable_vm_backup", {
    "subscription_id": "your-subscription-id",
    "vault_name": "my-backup-vault",
    "vault_resource_group": "backup-rg",
    "vm_resource_id": "/subscriptions/.../virtualMachines/my-vm",
    "policy_name": "DefaultPolicy"
})
```

### Example: Enable Disk Backup with Auto-Configuration

```python
# Using MCP client (pseudocode)
result = mcp_client.call_tool("enable_disk_backup", {
    "subscription_id": "your-subscription-id",
    "vault_name": "my-backup-vault",
    "vault_resource_group": "backup-rg",
    "disk_resource_id": "/subscriptions/.../disks/my-disk",
    "policy_name": "HourlyPolicy",
    "snapshot_resource_group_name": "disk-snapshots-rg",
    "auto_create_snapshot_rg": True,
    "auto_assign_roles": True
})
```

Response will include consent proposal if resources need to be created:
```json
{
  "requires_consent": true,
  "consent_proposal": {
    "action_type": "enable_backup",
    "description": "Enable disk backup with required resources and permissions",
    "resources_to_create": [...],
    "roles_to_assign": [...]
  }
}
```

## Available Tools

The server provides the following MCP tools:

### Vault Management
- `list_recovery_services_vaults` - List Recovery Services vaults
- `list_backup_vaults` - List Backup vaults (DataProtection)
- `create_recovery_services_vault` - Create Recovery Services vault
- `create_backup_vault` - Create Backup vault
- `get_vault_identity` - Get vault managed identity

### Backup Operations
- `list_protected_vms` - List protected VMs
- `list_protected_disks` - List protected disks
- `enable_vm_backup` - Enable VM backup
- `enable_disk_backup` - Enable disk backup with prerequisites check
- `trigger_vm_backup` - Trigger on-demand VM backup
- `trigger_disk_backup` - Trigger on-demand disk backup
- `create_vm_backup_policy` - Create VM backup policy
- `create_disk_backup_policy` - Create disk backup policy

### Monitoring
- `list_backup_jobs` - List backup jobs with filtering
- `get_job_status` - Get job status and details
- `diagnose_job_errors` - Diagnose errors with fix proposals

### Restore Operations
- `list_recovery_points` - List recovery points
- `restore_vm` - Restore Azure VM
- `restore_disk` - Restore Azure Disk

### Identity & RBAC
- `list_vault_role_assignments` - List vault identity roles
- `assign_role_to_vault` - Assign role to vault identity

### Networking
- `list_private_dns_zones` - List private DNS zones
- `create_private_dns_zone` - Create private DNS zone
- `create_private_endpoint_for_vault` - Create private endpoint (requires explicit consent)

## Troubleshooting

### Issue: "Azure subscription ID not found"

**Solution**: Ensure `.env` file has valid `AZURE_SUBSCRIPTION_ID`

### Issue: "Authentication failed"

**Solution**: 
1. Check if Azure CLI is logged in: `az account show`
2. Or verify service principal credentials in `.env`

### Issue: "Permission denied" errors

**Solution**: Ensure your account/service principal has appropriate roles:
- Minimum: `Backup Operator`
- Recommended: `Backup Contributor` + `User Access Administrator` (for auto-role assignment)

### Issue: Module import errors

**Solution**: 
```bash
# Reinstall dependencies
pip install --upgrade -r requirements.txt
```

## Docker Deployment

```bash
# Build image
docker build -t azure-backup-mcp .

# Run container
docker run -p 8000:8000 --env-file .env azure-backup-mcp
```

## Next Steps

1. Review the [README.md](README.md) for complete documentation
2. Check [PROJECT_STATUS.md](PROJECT_STATUS.md) for implementation details
3. Explore the API documentation (TODO)
4. Run integration tests with real Azure resources (after setup)

## Support

For issues or questions:
- Check the troubleshooting section in README.md
- Review Azure Backup documentation: https://learn.microsoft.com/azure/backup/
- Create an issue in the repository (if applicable)
