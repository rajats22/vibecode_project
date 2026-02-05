# Azure Backup MCP Server

A production-ready Model Context Protocol (MCP) Server for managing Azure Backup operations with comprehensive support for VM and Disk backups across multiple subscriptions.

## Features

- **Multi-Subscription Support**: Manage backups across multiple Azure subscriptions
- **VM & Disk Backup**: Complete support for Azure Virtual Machine and Disk backup operations
- **Automated RBAC**: Automatically assigns required roles with least-privilege principle (Disk Backup Reader, Disk Snapshot Contributor)
- **Intelligent Validation**: Pre-flight checks for resources, permissions, and configurations
- **REST API Integration**: Uses latest Azure Data Protection REST API (2023-05-01) for advanced scenarios
- **Comprehensive Error Handling**: Detailed error messages with actionable fix suggestions
- **Stateless Design**: Agent-driven orchestration, server provides tools only

## Prerequisites

Before deploying the server, ensure you have:

1. **Azure Account**
   - Active Azure subscription with Owner or Contributor + User Access Administrator roles
   - Azure CLI installed and authenticated (`az login`)
   - Subscription ID and Tenant ID

2. **Local Environment**
   - Python 3.11 or higher
   - Git (for cloning repository)
   - Windows, Linux, or macOS

3. **Permissions Required**
   - `Microsoft.Authorization/roleAssignments/write` - For RBAC configuration
   - `Microsoft.RecoveryServices/*` - For vault management
   - `Microsoft.DataProtection/*` - For backup operations
   - `Microsoft.Compute/disks/read` - For disk backup
   - `Microsoft.Compute/virtualMachines/read` - For VM backup

## Installation & Deployment

### Step 1: Clone Repository

```bash
git clone https://github.com/your-org/azure-backup-mcp.git
cd azure-backup-mcp
```

### Step 2: Create Virtual Environment

```bash
# Windows
python -m venv venv
venv\Scripts\activate

# Linux/macOS
python3 -m venv venv
source venv/bin/activate
```

### Step 3: Install Dependencies

```bash
pip install -r requirements.txt
```

### Step 4: Configure Environment

Create `.env` file from template:

```bash
# Windows
copy .env.example .env

# Linux/macOS
cp .env.example .env
```

Edit `.env` with your Azure credentials:

```env
# Required: Your Azure subscription ID
AZURE_SUBSCRIPTION_ID=929f2830-1c4c-463e-aec5-04b7d9fc1998

# Required: Your Azure tenant ID
AZURE_TENANT_ID=your-tenant-id-here

# Optional: Service Principal (recommended for production)
AZURE_CLIENT_ID=
AZURE_CLIENT_SECRET=

# Server configuration (defaults work for local development)
SERVER_HOST=localhost
SERVER_PORT=3000
LOG_LEVEL=INFO
```

### Step 5: Authenticate with Azure

The server uses Azure `DefaultAzureCredential` which tries authentication methods in this order:

**Option A: Azure CLI (Recommended for Development)**
```bash
az login
az account set --subscription 929f2830-1c4c-463e-aec5-04b7d9fc1998
```

**Option B: Service Principal (Recommended for Production)**
```bash
# Create service principal
az ad sp create-for-rbac --name "backup-mcp-server" --role Contributor --scopes /subscriptions/929f2830-1c4c-463e-aec5-04b7d9fc1998

# Add output values to .env file:
# AZURE_CLIENT_ID=<appId>
# AZURE_CLIENT_SECRET=<password>
# AZURE_TENANT_ID=<tenant>
```

**Option C: Managed Identity (For Azure-hosted deployments)**
- No configuration needed, works automatically when deployed to Azure VMs/App Services

### Step 6: Test Server Connection

```bash
python -m src.server
```

You should see:
```
INFO: Starting Azure Backup MCP Server
INFO: Server listening on http://localhost:3000
INFO: Authenticated with Azure subscription: 929f2830-1c4c-463e-aec5-04b7d9fc1998
```

Press `Ctrl+C` to stop the server.

## Connecting with Claude Desktop

To use this MCP server with Claude Desktop, you need to configure it in Claude's settings.

### Step 1: Locate Claude Desktop Config

The config file location varies by OS:

- **Windows**: `%APPDATA%\Claude\claude_desktop_config.json`
- **macOS**: `~/Library/Application Support/Claude/claude_desktop_config.json`
- **Linux**: `~/.config/Claude/claude_desktop_config.json`

### Step 2: Add MCP Server Configuration

Edit `claude_desktop_config.json` and add the server:

```json
{
  "mcpServers": {
    "azure-backup": {
      "command": "python",
      "args": [
        "-m",
        "src.server"
      ],
      "cwd": "C:\\Users\\YourUsername\\Documents\\azure-backup-mcp",
      "env": {
        "AZURE_SUBSCRIPTION_ID": "929f2830-1c4c-463e-aec5-04b7d9fc1998",
        "AZURE_TENANT_ID": "your-tenant-id-here"
      }
    }
  }
}
```

**Important Notes:**
- Replace `cwd` with the **absolute path** to your cloned repository
- Replace `AZURE_SUBSCRIPTION_ID` and `AZURE_TENANT_ID` with your actual values
- On Windows, use double backslashes (`\\`) in paths or forward slashes (`/`)
- Ensure your Python virtual environment is activated or use full path to Python executable

**For Windows with Virtual Environment:**
```json
{
  "mcpServers": {
    "azure-backup": {
      "command": "C:\\Users\\YourUsername\\Documents\\azure-backup-mcp\\venv\\Scripts\\python.exe",
      "args": ["-m", "src.server"],
      "cwd": "C:\\Users\\YourUsername\\Documents\\azure-backup-mcp"
    }
  }
}
```

### Step 3: Restart Claude Desktop

1. Completely quit Claude Desktop (not just close the window)
2. Start Claude Desktop again
3. Look for "Azure Backup MCP Server" in the available tools/servers list

### Step 4: Verify Connection

In Claude Desktop, try this prompt:
```
List all Recovery Services vaults and Backup vaults in my subscription
```

If successful, Claude will use the MCP server to query your Azure resources.

## Sample Prompts

Once connected to Claude Desktop, you can use these natural language prompts:

### Getting Started

**List All Vaults**
```
Show me all Recovery Services vaults and Backup vaults in my Azure subscription
```

**Check Vault Details**
```
What backup vaults do I have in East US? Show me their managed identity details
```

### VM Backup Operations

**Simple VM Backup Setup**
```
I want to set up backup for my VM named "prod-webserver" in resource group "production-rg". 
Create a Recovery Services vault if needed and set up daily backups with 30-day retention.
```

**Complete VM Protection**
```
Enable backup for this VM with these requirements:
- VM: prod-database-server in resource group app-prod-rg
- Region: East US
- Daily backups at 2 AM UTC
- Retention: 30 days for daily, 12 weeks for weekly backups
- Create vault and policy if they don't exist
```

**Note**: VM backups do NOT require explicit RBAC role assignments. The Recovery Services vault's system-assigned managed identity automatically has the necessary permissions.

### Disk Backup Operations

**Simple Disk Backup**
```
Enable backup for disk "data-disk-01" in resource group "storage-rg". 
Set up hourly backups every 4 hours with 7-day retention.
```

**Complete Disk Backup with RBAC**
```
I need to protect this disk:
- Disk name: critical-data-disk
- Resource group: data-rg  
- Region: East US

Please:
1. Create a Backup vault if needed
2. Create a snapshot resource group
3. Configure RBAC (Disk Backup Reader + Disk Snapshot Contributor)
4. Set up backup every 6 hours with 14-day retention
```

**Important**: Disk backups REQUIRE explicit RBAC role assignments:
- **Disk Backup Reader**: Assigned to the disk resource
- **Disk Snapshot Contributor**: Assigned to the snapshot resource group

The MCP server automatically handles these role assignments during disk backup enablement.

### Monitoring Operations

**Check Recent Backup Jobs**
```
Show me all backup jobs from the last 24 hours in vault "prod-backup-vault" 
in resource group "backup-rg"
```

**Get Job Status**
```
What's the status of backup jobs for my VM "app-server-01"? 
Show me the last successful backup time and any failures
```

### List Protected Resources

**List All Protected Items**
```
List all VMs and disks that are currently protected by backups in my subscription
```

**Check Specific Resource Protection**
```
Is my VM "database-server" in resource group "prod-rg" protected by backup? 
Show me the policy details
```

### Policy Management

**Create Custom VM Policy**
```
Create a VM backup policy named "WeeklyBackup" with:
- Weekly backups on Sundays at 3 AM
- Retention: 8 weeks
- Vault: prod-backup-vault in eastus-backup-rg
```

**Create Disk Backup Policy**
```
Create a disk backup policy with:
- Backup every 12 hours
- Retention: 30 days
- Vault: disk-backup-vault in region East US
```

## Project Structure

```
azure-backup-mcp/
├── src/
│   ├── server.py                    # Main MCP server entry point
│   ├── config.py                    # Configuration with Pydantic settings
│   ├── azure_clients/               # Azure SDK client wrappers
│   │   ├── auth_manager.py          # Authentication with DefaultAzureCredential
│   │   ├── vault_client.py          # Vault operations (RS + Backup vaults)
│   │   ├── backup_client.py         # Backup operations (VM + Disk)
│   │   ├── job_client.py            # Job monitoring and status
│   │   ├── restore_client.py        # Restore operations
│   │   ├── resource_client.py       # Resource group management
│   │   └── rbac_client.py           # RBAC role assignments
│   ├── tools/                       # MCP tool definitions
│   │   ├── vault_tools.py           # Vault management tools
│   │   ├── backup_tools.py          # Backup operation tools
│   │   ├── monitoring_tools.py      # Job monitoring tools
│   │   ├── restore_tools.py         # Restore operation tools
│   │   └── identity_tools.py        # RBAC management tools
│   └── utils/                       # Utility modules
│       ├── validators.py            # Input validation
│       ├── consent_manager.py       # User consent handling
│       ├── error_handler.py         # Error diagnostics
│       └── logger.py                # Structured logging
├── tests/                           # Comprehensive test suite
│   ├── test_vault_client.py         # Vault client tests
│   ├── test_backup_client.py        # Backup client tests
│   ├── test_rbac_client.py          # RBAC client tests
│   └── test_complete_e2e.py         # End-to-end integration tests
├── requirements.txt                 # Python dependencies
├── .env.example                     # Environment variables template
├── .gitignore                       # Git ignore rules
├── Dockerfile                       # Container image definition
└── README.md                        # This documentation
```

## Implementation Status

### ✅ Fully Implemented & Tested
- **Authentication**: DefaultAzureCredential with Azure CLI and Service Principal support
- **Vault Management**: 
  - Recovery Services vault creation and management
  - Backup vault (Data Protection) creation and management
  - System-assigned managed identity configuration
- **Backup Operations**:
  - VM backup enablement with policy assignment
  - Disk backup enablement with hourly/daily policies
  - Custom backup policy creation (VM: daily/weekly, Disk: hourly)
  - REST API integration for advanced disk backup policies (API 2023-05-01)
- **RBAC Management**:
  - Automatic role assignment for disk backups (Disk Backup Reader + Disk Snapshot Contributor)
  - Scope-specific role assignments (resource-level and RG-level)
  - RoleAssignmentCreateParameters model for proper SDK usage
- **Job Monitoring**: List and query backup job status
- **Protected Items**: List and query protected VMs and disks
- **Resource Management**: Resource group creation and management
- **Validation**: Pre-flight checks for resources, permissions, and configurations
- **Error Handling**: Comprehensive error diagnostics with actionable suggestions
- **Logging**: Structured logging with context and correlation

### 🔄 Partially Implemented
- **Restore Operations**: Structure in place, core logic implemented (needs additional testing)
- **Recovery Points**: List recovery points for VMs and disks

### 📋 Planned Features
- Cross-subscription backup support
- Private endpoint configuration for secure connectivity
- Advanced retention policies (monthly/yearly)
- Selective disk backup for multi-disk VMs
- Backup report generation and analytics

## Architecture & Design Decisions

### RBAC Strategy (Important!)

**VM Backups - No Explicit RBAC Required**
- Recovery Services vault's system-assigned managed identity automatically has necessary permissions
- No manual role assignments needed
- Works out-of-the-box once VM backup is enabled

**Disk Backups - Explicit RBAC Required**
- Requires two role assignments:
  1. **Disk Backup Reader** → Assigned at disk resource scope
  2. **Disk Snapshot Contributor** → Assigned at snapshot resource group scope
- The server automatically handles these assignments during `enable_disk_backup`
- Uses `RoleAssignmentCreateParameters` model (not dictionary) for proper SDK usage

### Policy Management

**VM Backup Policies**
- Managed via Azure SDK: `azure-mgmt-recoveryservicesbackup`
- Support daily and weekly backup schedules
- Granular retention settings (daily, weekly, monthly, yearly)
- Associated with Recovery Services vaults

**Disk Backup Policies**
- Managed via REST API: Azure Data Protection API 2023-05-01
- SDK limitations bypassed for advanced scenarios
- Required fields: `taggingCriteria` with `taggingPriority=99`
- Support hourly (4h, 6h, 8h, 12h) and daily schedules
- Associated with Backup vaults (Data Protection)

### Key Technical Fixes Applied

1. **RBAC SDK Issue**: 
   - Problem: Dictionary parameters caused `MalformedRoleAssignmentRequest` error
   - Solution: Use `RoleAssignmentCreateParameters` model from `azure.mgmt.authorization.models`

2. **Disk Backup Policy Creation**:
   - Problem: SDK missing required fields (`taggingCriteria`, `taggingPriority`)
   - Solution: Direct REST API calls with complete policy structure

3. **Disk Location Parameter**:
   - Problem: Backup instance creation requires actual disk location
   - Solution: Query disk via `ComputeManagementClient` to retrieve location before backup enablement

4. **VM Backup API Method**:
   - Problem: Incorrect async method usage
   - Solution: Use `create_or_update` (sync) instead of `begin_create_or_update`

### Stateless Design

- **No Server-Side State**: The MCP server doesn't maintain any state about jobs or operations
- **Agent-Driven**: Client agents (like Claude) drive the orchestration
- **Polling Model**: Agents poll for job status using provided tools
- **Idempotent Operations**: All operations can be safely retried

## Azure API Coverage

The server integrates with multiple Azure APIs using both SDK and REST endpoints:

### Azure SDK Packages
- `azure-identity` (2.19.0) - Authentication
- `azure-mgmt-recoveryservices` (3.0.0) - Recovery Services vaults
- `azure-mgmt-recoveryservicesbackup` (10.0.0) - VM backup operations
- `azure-mgmt-dataprotection` (2.0.1) - Backup vaults and disk backup
- `azure-mgmt-compute` (33.0.0) - VM and disk queries
- `azure-mgmt-network` (28.0.0) - Network resource management
- `azure-mgmt-authorization` (4.0.0) - RBAC management
- `azure-mgmt-resource` (24.0.0) - Resource groups

### REST API Endpoints
- **Azure Data Protection API 2023-05-01**: Advanced disk backup policy management
- **Recovery Services Backup API 2024-04-01**: VM backup operations
- **Authorization API 2022-04-01**: Role assignments

### Implemented Operations

**Vault Management**
- ✅ List Recovery Services vaults (subscription/RG scope)
- ✅ Create/update Recovery Services vault
- ✅ List Backup vaults (Data Protection)
- ✅ Create/update Backup vault
- ✅ Configure system-assigned managed identity

**Backup Operations**
- ✅ Enable VM backup protection
- ✅ Enable disk backup protection
- ✅ Create VM backup policies (daily/weekly)
- ✅ Create disk backup policies (hourly/daily via REST)
- ✅ List protected VMs and disks
- ✅ Get protection status

**Job Management**
- ✅ List backup jobs (with filtering)
- ✅ Get job status and details
- ✅ Query job progress

**RBAC & Identity**
- ✅ List role assignments (with scope filtering)
- ✅ Create role assignments with RoleAssignmentCreateParameters
- ✅ Check existing role assignments
- ✅ Validate permissions

**Resource Queries**
- ✅ Get disk properties (location, size, SKU)
- ✅ Get VM properties (location, OS, size)
- ✅ List resources in subscription/RG

## Troubleshooting

### Common Issues and Solutions

**Issue 1: "MalformedRoleAssignmentRequest" Error**
```
Error: The request to create role assignment is malformed
```
**Solution**: The server now uses `RoleAssignmentCreateParameters` model instead of dictionary. If you encounter this, ensure you're using the latest version of the code.

**Issue 2: Disk Backup Policy - "Missing Member: taggingPriority"**
```
Error: The request is missing required parameter 'taggingPriority'
```
**Solution**: The server uses REST API (2023-05-01) to bypass SDK limitations. This is handled automatically in `backup_client.py`.

**Issue 3: "Parameter ResourceLocation in request is invalid"**
```
Error: The resource location does not match
```
**Solution**: The server now queries the actual disk location via ComputeManagementClient before creating backup instances. Ensure the disk exists in the specified resource group.

**Issue 4: Authentication Failures**
```
Error: DefaultAzureCredential failed to retrieve a token
```
**Solutions**:
- Run `az login` if using Azure CLI authentication
- Verify `AZURE_SUBSCRIPTION_ID` and `AZURE_TENANT_ID` in `.env`
- For Service Principal, ensure `AZURE_CLIENT_ID` and `AZURE_CLIENT_SECRET` are correct
- Check that the account has necessary permissions (Contributor + User Access Administrator)

**Issue 5: "Disk backup requires RBAC roles but VM backup failed"**
```
Error: Role assignment failed for VM backup
```
**Solution**: VM backups do NOT require explicit RBAC role assignments. The error might be from trying to assign unnecessary roles. The server automatically skips RBAC for VM backups.

**Issue 6: Claude Desktop Can't Find Server**
```
MCP server "azure-backup" not responding
```
**Solutions**:
- Verify the `cwd` path in `claude_desktop_config.json` is absolute and correct
- Ensure Python path points to virtual environment with dependencies installed
- Check that `.env` file exists in the server directory with correct values
- Restart Claude Desktop completely (quit and relaunch)
- Check server logs for startup errors

**Issue 7: Permission Denied for RBAC Operations**
```
Error: The client does not have authorization to perform action 'Microsoft.Authorization/roleAssignments/write'
```
**Solution**: Your Azure account needs "User Access Administrator" or "Owner" role. Contact your Azure administrator to grant these permissions.

### Debug Mode

Enable detailed logging by setting in `.env`:
```env
LOG_LEVEL=DEBUG
```

This will output detailed API calls, request/response payloads, and internal state for troubleshooting.

### Getting Help

- Check server logs for detailed error messages
- Verify Azure resource states using Azure Portal or `az cli`
- Review the test suite in `tests/` for working examples
- Ensure you're using the latest version of the codebase

## Development & Testing

### Running Tests

The project includes comprehensive tests:

```bash
# Run all tests
pytest tests/

# Run specific test file
pytest tests/test_rbac_client.py

# Run end-to-end tests (creates real Azure resources!)
pytest tests/test_complete_e2e.py

# Run with verbose output
pytest tests/ -v
```

**Warning**: End-to-end tests create real Azure resources and may incur costs. Clean up resources after testing.

### Manual Testing

You can test the server directly using the MCP test client or Claude Desktop:

1. Start the server: `python -m src.server`
2. Connect Claude Desktop (see configuration above)
3. Use sample prompts to test operations
4. Monitor server logs for detailed execution flow

## Docker Deployment

The server can be containerized for production deployment:

```bash
# Build image
docker build -t azure-backup-mcp:latest .

# Run container
docker run -d \
  --name azure-backup-mcp \
  -p 3000:3000 \
  -e AZURE_SUBSCRIPTION_ID=your-subscription-id \
  -e AZURE_TENANT_ID=your-tenant-id \
  -e AZURE_CLIENT_ID=your-client-id \
  -e AZURE_CLIENT_SECRET=your-client-secret \
  azure-backup-mcp:latest

# View logs
docker logs -f azure-backup-mcp
```

For production deployments, consider:
- Using Azure Container Instances or Azure Kubernetes Service
- Enabling managed identity authentication (no secrets needed)
- Implementing health checks and monitoring
- Using Azure Key Vault for secrets management

## Security Best Practices

1. **Never commit `.env` file**: Contains sensitive credentials
2. **Use Managed Identity**: When deploying to Azure (VMs, Container Instances, App Services)
3. **Least Privilege**: Assign minimal required roles to service principals
4. **Rotate Secrets**: Regularly rotate service principal secrets
5. **Audit Logs**: Enable Azure Activity Log for RBAC changes
6. **Network Security**: Restrict server access using firewalls/NSGs when deployed in Azure

## Contributing

Contributions are welcome! Please:

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

Please ensure:
- Code follows PEP 8 style guidelines
- All tests pass (`pytest tests/`)
- New features include tests
- Documentation is updated

## License

[Specify your license here - e.g., MIT, Apache 2.0]

## Acknowledgments

- Built using the [Model Context Protocol](https://modelcontextprotocol.io/) by Anthropic
- Azure SDK for Python by Microsoft
- Tested extensively with Azure Backup services

## Support & Feedback

For issues, questions, or feedback:
- Open an issue on GitHub
- Check Azure Backup documentation: https://learn.microsoft.com/azure/backup/
- Review MCP documentation: https://modelcontextprotocol.io/

---

**Production Ready**: This server has been extensively tested with real Azure resources and is ready for production use. All core backup operations (VM and Disk) are fully functional with proper RBAC handling.
