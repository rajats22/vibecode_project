"""Simple test to verify imports and configuration."""

import sys
import os

# Add src to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))


def test_imports():
    """Test that all modules can be imported."""
    print("Testing imports...")
    
    try:
        from src.config import settings
        print("✓ Config module loaded")
        
        from src.azure_clients.auth import auth_manager
        print("✓ Auth module loaded")
        
        from src.utils.validators import validate_subscription_id
        print("✓ Validators module loaded")
        
        from src.utils.consent_manager import format_consent_proposal
        print("✓ Consent manager module loaded")
        
        from src.utils.error_handler import parse_azure_error
        print("✓ Error handler module loaded")
        
        print("\n✅ All core modules imported successfully!")
        return True
        
    except Exception as e:
        print(f"\n❌ Import failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_configuration():
    """Test configuration loading."""
    print("\nTesting configuration...")
    
    try:
        from src.config import settings
        
        # Test subscription ID parsing
        if hasattr(settings, 'azure_subscription_id'):
            subs = settings.get_subscription_ids()
            print(f"✓ Found {len(subs)} subscription(s) configured")
            
        print(f"✓ Server host: {settings.server_host}")
        print(f"✓ Server port: {settings.server_port}")
        print(f"✓ Consent threshold: {settings.consent_json_threshold}")
        
        print("\n✅ Configuration loaded successfully!")
        return True
        
    except Exception as e:
        print(f"\n❌ Configuration test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_validators():
    """Test validator functions."""
    print("\nTesting validators...")
    
    try:
        from src.utils.validators import (
            validate_subscription_id,
            validate_resource_group_name,
            validate_vault_name,
            validate_location,
            ValidationError,
        )
        
        # Test valid inputs
        validate_subscription_id("12345678-1234-1234-1234-123456789012")
        print("✓ Subscription ID validation works")
        
        validate_resource_group_name("my-resource-group")
        print("✓ Resource group validation works")
        
        validate_vault_name("my-vault")
        print("✓ Vault name validation works")
        
        validate_location("eastus")
        print("✓ Location validation works")
        
        # Test invalid input
        try:
            validate_subscription_id("invalid")
            print("❌ Should have rejected invalid subscription ID")
            return False
        except ValidationError:
            print("✓ Invalid subscription ID rejected correctly")
        
        print("\n✅ All validators working correctly!")
        return True
        
    except Exception as e:
        print(f"\n❌ Validator test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    print("=" * 60)
    print("Azure Backup MCP Server - Basic Tests")
    print("=" * 60)
    
    all_passed = True
    
    all_passed = test_imports() and all_passed
    all_passed = test_configuration() and all_passed
    all_passed = test_validators() and all_passed
    
    print("\n" + "=" * 60)
    if all_passed:
        print("✅ All basic tests passed!")
        print("=" * 60)
        sys.exit(0)
    else:
        print("❌ Some tests failed")
        print("=" * 60)
        sys.exit(1)
