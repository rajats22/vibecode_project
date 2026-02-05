# Example Prompts for Azure Backup MCP Server

This document provides example prompts that users can use when interacting with an AI agent that has access to the Azure Backup MCP Server.

## Getting Started

### Basic Information Queries

**Prompt 1: List All Vaults**
```
Show me all Recovery Services vaults and Backup vaults in my Azure subscription.
```

**Prompt 2: Check Vault Details**
```
What vaults do I have in the East US region? Show me their managed identity details.
```

**Prompt 3: Multi-Subscription Overview**
```
I have three Azure subscriptions. Can you list all backup vaults across all of them?
```

## Setting Up Backups

### VM Backup Setup

**Prompt 4: Simple VM Backup**
```
I want to set up backup for my VM named "prod-webserver-01" in resource group "production-rg". 
Use the vault "prod-backup-vault" and create a daily backup policy that keeps backups for 30 days.
```

**Prompt 5: Complete VM Backup Setup**
```
I need to protect my virtual machine with these details:
- VM: /subscriptions/929f2830-1c4c-463e-aec5-04b7d9fc1998/resourceGroups/app-prod-rg/providers/Microsoft.Compute/virtualMachines/app-server
- Create a new vault if needed in East US
- Set up daily backups at 2 AM
- Keep daily backups for 30 days, weekly for 12 weeks
- Make sure all required permissions are configured
```

**Prompt 6: Batch VM Protection**
```
I have 5 VMs in resource group "web-tier-rg" that need backup protection. 
Can you enable backup for all of them using the vault "webserver-backup-vault" 
and the policy "DailyBackup"?
```

### Disk Backup Setup

**Prompt 7: Simple Disk Backup**
```
Enable backup for my disk "data-disk-01" in resource group "storage-rg". 
Create a backup vault if needed and set up hourly backups every 4 hours.
```

**Prompt 8: Disk Backup with Prerequisites**
```
I want to back up this disk:
/subscriptions/929f2830-1c4c-463e-aec5-04b7d9fc1998/resourceGroups/data-rg/providers/Microsoft.Compute/disks/critical-data-disk

Please:
1. Create a backup vault in East US if one doesn't exist
2. Create a snapshot resource group called "disk-snapshots-eastus"
3. Assign all required roles to the vault's managed identity
4. Set up backup every 6 hours with 7-day retention
5. Show me what will be created before proceeding
```

**Prompt 9: Cross-Subscription Disk Backup**
```
My disk is in subscription A but I want to back it up to a vault in subscription B. 
Can you help me configure this with all the necessary cross-subscription permissions?
```

## Monitoring and Status

### Job Monitoring

**Prompt 10: Check Recent Backups**
```
Show me all backup jobs from the last 24 hours in vault "prod-backup-vault". 
Highlight any failed or in-progress jobs.
```

**Prompt 11: Detailed Job Status**
```
What's the status of the backup job that started this morning? 
The vault is "app-backup-vault" in resource group "backup-rg".
```

**Prompt 12: Monitor Specific Resource**
```
I need to check the backup status of my VM "database-server-01". 
When was the last successful backup? Are there any pending or failed jobs?
```

### Health Checks

**Prompt 13: Vault Health Check**
```
Run a health check on my vault "prod-backup-vault". 
Show me:
- How many items are protected
- Any failed backups in the last week
- Storage consumption
- Vault configuration (soft delete, immutability status)
```

**Prompt 14: Protected Items Audit**
```
List all VMs and disks that are currently protected by backups across all my vaults.
Show me which ones haven't had a successful backup in the last 3 days.
```

## Troubleshooting

### Error Diagnosis

**Prompt 15: Diagnose Failed Backup**
```
My VM backup failed this morning with job ID "abc123-def456". 
Can you diagnose what went wrong and suggest how to fix it?
```

**Prompt 16: Fix Backup Issues**
```
I'm seeing backup failures for "app-server-vm". The error says something about 
"VM not running". Can you diagnose the issue and help me fix it?
```

**Prompt 17: Permission Problems**
```
My disk backup is failing with an authorization error. 
Check if the vault has all the required role assignments and fix any missing permissions.
```

**Prompt 18: Comprehensive Troubleshooting**
```
I've been having backup failures for the past week in vault "prod-vault". 
Can you:
1. Show me all failed jobs
2. Categorize the errors
3. Provide fix recommendations for each type
4. If possible, automatically fix permission-related issues
```

## Restore Operations

### Simple Restores

**Prompt 19: List Recovery Points**
```
Show me all available recovery points for VM "prod-database" from the last 30 days.
```

**Prompt 20: Restore VM**
```
I need to restore "web-server-02" from yesterday's backup to a new VM called "web-server-02-restored" 
in resource group "recovery-rg".
```

**Prompt 21: Restore Disk**
```
Restore my disk from the recovery point taken at 2024-01-15T10:00:00Z. 
Create a new disk called "data-disk-recovered" in the "recovery-rg" resource group.
```

### Complex Restore Scenarios

**Prompt 22: Cross-Region Restore**
```
I need to restore a VM from my East US vault to a new location in West Europe. 
The source VM is "app-server-prod" and I want to create "app-server-dr" in the DR resource group.
```

**Prompt 23: Point-in-Time Restore**
```
My database disk got corrupted around 2 PM today. Show me recovery points from 
between 1 PM and 2 PM, and help me restore to the last good point before the corruption.
```

**Prompt 24: Emergency Restore**
```
URGENT: Production VM is down. I need to restore "payment-server" from the most recent 
recovery point as quickly as possible. Show me the steps and execute the restore.
```

## Policy Management

### Policy Creation

**Prompt 25: Create Custom VM Policy**
```
Create a backup policy for VMs with these requirements:
- Daily backups at 11 PM
- Keep daily backups for 60 days
- Keep weekly backups (Sundays) for 24 weeks
- Keep monthly backups for 12 months
- 5-day instant restore snapshot
Name it "Extended-Retention-Policy"
```

**Prompt 26: Create Disk Policy**
```
I need a disk backup policy that:
- Backs up every 2 hours during business hours (8 AM - 6 PM)
- Keeps snapshots for 14 days
- Name: "Business-Hours-Disk-Policy"
```

**Prompt 27: Compare Policies**
```
Show me all backup policies in vault "prod-vault" and compare their retention settings. 
Which one would be best for my compliance requirements of 90-day retention?
```

## Compliance and Security

### Security Configuration

**Prompt 28: Enable Vault Security Features**
```
I need to harden my vault "critical-backup-vault":
1. Enable soft delete with maximum retention (90 days)
2. Enable immutability in locked state
3. Configure CMK encryption using my Key Vault key
4. Show me the security implications of each change
```

**Prompt 29: Audit Vault Permissions**
```
Audit all role assignments for the managed identity of vault "prod-backup-vault".
Show me:
- What permissions it has
- Where they're assigned (which scopes)
- If any are overly permissive
```

**Prompt 30: Private Endpoint Setup**
```
I need to configure private network access for my backup vault. 
Set up a private endpoint connected to my VNet "prod-vnet" in subnet "backup-subnet", 
and configure the necessary DNS zones. Walk me through each step.
```

### Compliance Reporting

**Prompt 31: Backup Compliance Report**
```
Generate a compliance report for all my protected resources:
- Which VMs/disks are backed up
- Which ones are NOT backed up but should be (tag: backup=required)
- Backup frequency and retention for each
- Any policy violations (e.g., retention less than 30 days)
```

**Prompt 32: Immutability Status**
```
Show me which of my backup vaults have immutability enabled. 
For vaults that don't, explain how to enable it and the implications.
```

## Advanced Workflows

### Automated Setup

**Prompt 33: Setup Backup for New Project**
```
I'm starting a new project in resource group "project-alpha-rg" in West US. 
Set up the complete backup infrastructure:
1. Create a Recovery Services vault
2. Create a Backup vault for disks
3. Create standard policies (daily VM backup, 4-hour disk backup)
4. Enable managed identity
5. Prepare for protecting resources (role assignments)
```

**Prompt 34: Disaster Recovery Setup**
```
Help me set up a disaster recovery backup strategy:
- Primary region: East US (existing vault: "prod-backup-east")
- DR region: West US (need to create vault: "prod-backup-west")
- Enable geo-redundant storage
- Set up cross-region restore capability
- Document the recovery process
```

**Prompt 35: Multi-Tier Backup Strategy**
```
I need different backup policies for different tiers:
- Tier 1 (Critical): Daily backups, 90-day retention, 2-hour RPO for disks
- Tier 2 (Important): Daily backups, 30-day retention, 4-hour RPO for disks
- Tier 3 (Standard): Weekly backups, 14-day retention

Create these policies and help me apply them based on resource tags.
```

### Bulk Operations

**Prompt 36: Protect All Tagged Resources**
```
Find all VMs with tag "environment=production" in subscription "929f2830-1c4c-463e-aec5-04b7d9fc1998"
and enable backup for them using vault "prod-backup-vault" with policy "Production-Daily".
```

**Prompt 37: Trigger Backups Before Maintenance**
```
We're doing maintenance on all servers in resource group "app-tier" tomorrow. 
Trigger on-demand backups for all protected VMs in that resource group right now, 
with 14-day retention.
```

**Prompt 38: Clean Up Old Vaults**
```
Show me all backup vaults that:
- Have zero protected items
- Haven't had any backup jobs in the last 90 days
Help me safely delete them (with soft delete protection).
```

## Cost Optimization

**Prompt 39: Backup Cost Analysis**
```
Analyze my backup costs:
- How much storage is each vault using?
- Which protected items consume the most space?
- Can I optimize retention policies to reduce costs?
- Show me the cost trend over the last 3 months
```

**Prompt 40: Optimize Retention Policies**
```
Review my backup policies and suggest optimizations to reduce costs while 
maintaining compliance with our 30-day minimum retention requirement.
```

## Integration and Automation

**Prompt 41: Create Backup on VM Creation**
```
Set up automation so that whenever a new VM is created with tag "backup=required", 
it's automatically added to backup vault "auto-backup-vault" with the "DefaultPolicy".
```

**Prompt 42: Backup Status Notifications**
```
Configure monitoring so that:
- I'm notified if any backup fails
- I get a weekly summary of all backup jobs
- I'm alerted if any critical VM hasn't been backed up in 48 hours
```

**Prompt 43: Integrate with ITSM**
```
When a backup fails, create a ticket in our ITSM system with:
- Resource name
- Error details
- Recommended fix
- Priority based on resource tags
```

## Learning and Documentation

**Prompt 44: Explain My Backup Setup**
```
Explain my current backup configuration:
- What vaults do I have?
- What's protected and how?
- What are my retention policies?
- Are there any gaps or risks?
Make it easy to understand for my team.
```

**Prompt 45: Best Practices Check**
```
Review my backup configuration against Azure best practices:
- Am I using appropriate retention periods?
- Is geo-redundancy enabled where it should be?
- Are vaults properly secured (immutability, soft delete)?
- Are there any compliance risks?
```

**Prompt 46: Generate Backup Documentation**
```
Create documentation for my team explaining:
- How to restore a VM from backup
- How to trigger on-demand backups
- What to do if a backup fails
- Our backup policies and retention schedules
```

## Emergency Scenarios

**Prompt 47: Ransomware Response**
```
EMERGENCY: Potential ransomware detected. 
1. Show me the last clean backup for all critical VMs (tag: tier=1)
2. Verify vault immutability is enabled
3. Check if any backup jobs were tampered with
4. Prepare restore plan for affected systems
```

**Prompt 48: Data Recovery After Deletion**
```
A critical disk was accidentally deleted 2 hours ago. 
Can you help me recover it from backup? The disk was "customer-database-disk" 
in resource group "databases-prod-rg".
```

**Prompt 49: Region Outage Recovery**
```
East US region is down. I need to restore all critical workloads (tag: tier=critical) 
to West US from the most recent recovery points. What's the recovery plan?
```

---

## Tips for Effective Prompts

### Be Specific
✅ **Good**: "Enable backup for VM 'web-server-01' in vault 'prod-vault' with daily backups"
❌ **Vague**: "Set up backup"

### Provide Context
✅ **Good**: "My backup failed. Job ID is 'abc123', vault is 'prod-vault', resource group 'backup-rg'"
❌ **Insufficient**: "Backup failed, help"

### State Your Goal
✅ **Good**: "I need 90-day retention for compliance. Create a policy meeting this requirement"
❌ **Unclear**: "Create a policy"

### Ask for Explanations
✅ **Good**: "Explain what permissions will be assigned and why before enabling disk backup"
❌ **Risky**: "Just enable backup" (without understanding)

### Use Multi-Step Requests
✅ **Good**: "First show me what will be created, then if I approve, proceed with the setup"
❌ **Better**: Let the agent propose actions for your approval

### Include Constraints
✅ **Good**: "Set up backup but don't exceed $100/month in costs"
✅ **Good**: "Only use resources in East US region"
✅ **Good**: "Ensure compliance with our 30-day retention policy"

---

## Prompt Templates

### Template 1: Setup New Backup
```
Set up backup for [RESOURCE_TYPE] named "[RESOURCE_NAME]" in resource group "[RG_NAME]":
- Vault: [VAULT_NAME] (create if needed)
- Policy: [POLICY_REQUIREMENTS]
- Location: [REGION]
- Auto-configure all prerequisites
- Show me what will be created before proceeding
```

### Template 2: Troubleshoot Issue
```
I'm having issues with [OPERATION] on [RESOURCE]:
- Error message: [ERROR_DETAILS]
- When it started: [TIMEFRAME]
- Vault: [VAULT_NAME]

Please:
1. Diagnose the root cause
2. Suggest fixes
3. If possible, fix automatically with my approval
```

### Template 3: Restore Request
```
Restore [RESOURCE_NAME] from [VAULT_NAME]:
- Recovery point: [TIME/DATE or "most recent"]
- Target location: [SUBSCRIPTION/RG/REGION]
- Target name: [NEW_RESOURCE_NAME]
- Verify prerequisites before starting
```

### Template 4: Compliance Check
```
Audit my backup setup for [COMPLIANCE_REQUIREMENT]:
- Check all vaults in [SCOPE]
- Verify [SPECIFIC_SETTINGS]
- Report any violations
- Suggest remediation steps
```

---

## Integration with AI Agents

These prompts work with AI agents that have access to the Azure Backup MCP Server. The agent will:

1. **Understand** your natural language request
2. **Call** the appropriate MCP tools
3. **Check** prerequisites and permissions
4. **Propose** actions with consent workflows
5. **Execute** approved operations
6. **Report** results and next steps

**Example Interaction:**

**User:** "Enable backup for my VM prod-web-01 in vault backup-vault-east"

**Agent:** "I'll set up backup for your VM. First, let me check the prerequisites:
- ✅ VM exists and is running
- ✅ Vault exists with managed identity
- ⚠️ Need to assign 'Virtual Machine Contributor' role to vault identity
- ⚠️ Need to create backup policy (using defaults: daily at 2 AM, 30-day retention)

**Resources to create:**
1. Role Assignment: Virtual Machine Contributor on VM resource group
2. Backup Policy: DefaultVMPolicy (if not exists)

**Approve to proceed?**"

**User:** "Yes, proceed"

**Agent:** "✅ Role assigned successfully
✅ Policy created
✅ VM backup enabled
📋 Job ID: job-abc-123

Use 'check status of job job-abc-123' to monitor progress."

---

This collection of prompts demonstrates the full capability of the Azure Backup MCP Server and helps users interact naturally with the system through AI agents.
