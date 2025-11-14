"""Rollback to previous release"""

from bridge_tool.config_loader import ConfigLoader
from bridge_tool.services.ssh_client import SSHClientManager


def run_rollback(list_releases=False, release=None):
    """
    Rollback to previous release
    
    Args:
        list_releases: List available releases
        release: Specific release to rollback to
    """
    
    print("="* 60)
    print("Bridge Tool - Rollback")
    print("="* 60)
    
    # Load configuration
    print("\n1. Loading configuration...")
    try:
        config_loader = ConfigLoader()
        config = config_loader.load()
        print("✓ Configuration loaded")
    except Exception as e:
        print(f"✗ Failed to load configuration: {e}")
        return False
    
    # Connect to server
    print("\n2. Connecting to server...")
    with SSHClientManager(config.get('server', {})) as ssh:
        if not ssh.client:
            print("✗ Failed to connect to server")
            return False
        
        releases_path = config.get('paths', {}).get('remote', {}).get('releases', '/srv/ai_system/releases')
        current_path = config.get('paths', {}).get('remote', {}).get('current', '/srv/ai_system/current')
        service_name = config.get('deployment', {}).get('service_name', 'ai_agents')
        
        # List available releases
        print("\n3. Available releases:")
        exit_code, stdout, _ = ssh.execute_command(f'ls -1t {releases_path}')
        
        if exit_code != 0 or not stdout.strip():
            print("✗ No releases found")
            return False
        
        releases = stdout.strip().split('\n')
        
        # Get current release
        exit_code, current_release, _ = ssh.execute_command(f'readlink {current_path}')
        current_release = current_release.strip() if exit_code == 0 else 'unknown'
        
        print(f"\nCurrent release: {current_release}")
        print(f"\nAvailable releases ({len(releases)}):")
        for i, rel in enumerate(releases, 1):
            marker = " <- CURRENT" if rel.strip() in current_release else ""
            print(f"  {i}. {rel.strip()}{marker}")
        
        if list_releases:
            return True
        
        # Select release for rollback
        if not release:
            if len(releases) < 2:
                print("\n✗ No previous release available for rollback")
                return False
            
            # Use the second release (previous one)
            release = releases[1].strip()
            print(f"\nRolling back to: {release}")
        else:
            if release not in [r.strip() for r in releases]:
                print(f"\n✗ Release '{release}' not found")
                return False
            print(f"\nRolling back to: {release}")
        
        # Confirm rollback
        response = input("\nAre you sure you want to rollback? (y/N): ")
        if response.lower() != 'y':
            print("Rollback cancelled")
            return False
        
        # Perform rollback
        print("\n4. Performing rollback...")
        
        release_path = f"{releases_path}/{release}"
        
        rollback_commands = [
            # Stop service
            f"systemctl stop {service_name} 2>/dev/null || true",
            
            # Update symlink
            f"rm -f {current_path}",
            f"ln -s {release_path} {current_path}",
            
            # Restart service
            f"systemctl start {service_name} 2>/dev/null || true"
        ]
        
        results = ssh.execute_commands(rollback_commands, stop_on_error=False)
        
        # Verify rollback
        print("\n5. Verifying rollback...")
        exit_code, new_current, _ = ssh.execute_command(f'readlink {current_path}')
        
        if exit_code == 0 and release in new_current:
            print(f"✓ Rollback successful")
            print(f"Current release: {new_current.strip()}")
            
            # Check service status
            exit_code, status, _ = ssh.execute_command(f'systemctl is-active {service_name} 2>&1 || echo "manual"')
            if 'active' in status.lower():
                print(f"✓ Service is active")
            else:
                print(f"⚠️  Service status: {status.strip()}")
                print("You may need to start the service manually")
            
            return True
        else:
            print(f"✗ Rollback verification failed")
            return False
