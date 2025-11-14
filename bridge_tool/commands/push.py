"""Push/Deploy command"""

import os
from datetime import datetime
from pathlib import Path
from bridge_tool.config_loader import ConfigLoader
from bridge_tool.services.ssh_client import SSHClientManager
from bridge_tool.services.sync_manager import SyncManager


def run_push(dry_run=False, skip_backup=False, skip_verify=False):
    """
    Deploy to production server
    
    Args:
        dry_run: Test without actual deployment
        skip_backup: Skip pre-deployment backup
        skip_verify: Skip post-deployment verification
    """
    
    print("="* 60)
    print(f"{'[DRY RUN] ' if dry_run else ''}Bridge Tool - Push/Deploy")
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
    
    # Create timestamped release directory
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    release_name = f"release_{timestamp}"
    
    server_config = config.get('server', {})
    paths_config = config.get('paths', {})
    deployment_config = config.get('deployment', {})
    
    releases_path = paths_config.get('remote', {}).get('releases', '/srv/ai_system/releases')
    current_path = paths_config.get('remote', {}).get('current', '/srv/ai_system/current')
    release_path = f"{releases_path}/{release_name}"
    
    # Connect to server
    print("\n2. Connecting to server...")
    with SSHClientManager(server_config) as ssh:
        if not ssh.client:
            print("✗ Failed to connect to server")
            return False
        
        # Create release directory
        print(f"\n3. Creating release directory: {release_path}")
        if not dry_run:
            ssh.create_directory(release_path)
        else:
            print(f"Would create: {release_path}")
        
        # Backup if needed
        if not skip_backup and not dry_run:
            print("\n4. Creating pre-deployment backup...")
            backup_commands = [
                f"mkdir -p {paths_config.get('remote', {}).get('backups', '/srv/ai_system/backups')}/pre_deploy_{timestamp}",
                f"cp -r {current_path}/configs {paths_config.get('remote', {}).get('backups')}/pre_deploy_{timestamp}/ 2>/dev/null || true",
                f"cp -r {current_path}/logs {paths_config.get('remote', {}).get('backups')}/pre_deploy_{timestamp}/ 2>/dev/null || true"
            ]
            ssh.execute_commands(backup_commands, stop_on_error=False)
        
        # Sync files
        print(f"\n{'4' if skip_backup else '5'}. Syncing files...")
        sync_manager = SyncManager(ssh, config)
        
        # Try rsync first if configured
        if config.get('sync', {}).get('prefer_rsync', False):
            print("Attempting rsync...")
            if not sync_manager.sync_directory_rsync(release_path, dry_run):
                print("Falling back to SFTP...")
                total, transferred, errors = sync_manager.sync_files(release_path, dry_run)
                print(f"\nSync complete: {transferred}/{total} files transferred")
                if errors:
                    print(f"Errors: {len(errors)}")
                    for error in errors[:5]:
                        print(f"  - {error}")
        else:
            total, transferred, errors = sync_manager.sync_files(release_path, dry_run)
            print(f"\nSync complete: {transferred}/{total} files transferred")
            if errors:
                print(f"Errors: {len(errors)}")
                for error in errors[:5]:
                    print(f"  - {error}")
        
        # Run post-deployment scripts
        if not dry_run:
            print(f"\n{'5' if skip_backup else '6'}. Running post-deployment scripts...")
            post_scripts = deployment_config.get('scripts', {}).get('post_deploy', [])
            
            for script in post_scripts:
                script_name = script.get('name', 'Unknown')
                script_cmd = script.get('command', '')
                
                if script_cmd:
                    print(f"  Running: {script_name}")
                    exit_code, stdout, stderr = ssh.execute_command(f"cd {release_path} && {script_cmd}")
                    
                    if exit_code == 0:
                        print(f"  ✓ {script_name} completed")
                    else:
                        print(f"  ✗ {script_name} failed")
                        if stderr:
                            print(f"    Error: {stderr[:200]}")
            
            # Update symlink to current release
            print(f"\n{'6' if skip_backup else '7'}. Updating current symlink...")
            symlink_commands = [
                f"rm -f {current_path}",
                f"ln -s {release_path} {current_path}"
            ]
            ssh.execute_commands(symlink_commands)
            
            # Cleanup old releases
            keep_releases = deployment_config.get('keep_releases', 5)
            print(f"\n{'7' if skip_backup else '8'}. Cleaning up old releases (keeping last {keep_releases})...")
            cleanup_cmd = f"""
            cd {releases_path} && ls -t | tail -n +{keep_releases + 1} | xargs -r rm -rf
            """
            ssh.execute_command(cleanup_cmd)
            
            # Verify deployment
            if not skip_verify:
                print(f"\n{'8' if skip_backup else '9'}. Verifying deployment...")
                verify_cmd = f"cd {current_path} && python3 main.py status"
                exit_code, stdout, stderr = ssh.execute_command(verify_cmd, timeout=30)
                
                if exit_code == 0:
                    print("✓ Deployment verified successfully")
                else:
                    print("⚠️  Deployment verification failed")
                    print(f"You may need to check the system manually")
        
        print("\n" + "="* 60)
        if dry_run:
            print("DRY RUN COMPLETE - No changes were made")
        else:
            print("✓ DEPLOYMENT COMPLETE")
            print(f"Release: {release_name}")
            print(f"Path: {release_path}")
        print("="* 60)
        
        return True
