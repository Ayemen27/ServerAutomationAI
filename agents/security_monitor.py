import os
import re
import time
from datetime import datetime, timedelta
from typing import Dict, List
from pathlib import Path
import yaml
from collections import defaultdict
from tools.logger import get_logger
from tools.agent_communication import get_communication_system


class SecurityMonitor:
    def __init__(self):
        self.logger = get_logger('security_monitor')
        self.config = self._load_config()
        self.comm_system = get_communication_system()
        
        self.agent_name = 'security_monitor'
        self.running = False
        
        agent_config = self.config.get('agents', {}).get('security_monitor', {})
        self.check_interval = agent_config.get('check_interval', 60)
        self.monitored_ports = agent_config.get('monitored_ports', [])
        self.max_failed_logins = agent_config.get('max_failed_logins', 5)
        
        self.failed_login_attempts = defaultdict(list)
        self.security_events = []
        self.max_events = 1000
        
        self.comm_system.register_agent(self.agent_name)
        self.logger.info("Security Monitor initialized")
    
    def _load_config(self):
        config_path = Path(__file__).parent.parent / 'configs' / 'config.yaml'
        with open(config_path, 'r', encoding='utf-8') as f:
            return yaml.safe_load(f)
    
    def start(self):
        self.running = True
        self.logger.info("Security Monitor started")
        
        try:
            while self.running:
                self._perform_security_checks()
                self._cleanup_old_events()
                time.sleep(self.check_interval)
        except KeyboardInterrupt:
            self.logger.info("Security Monitor shutting down...")
            self.stop()
    
    def stop(self):
        self.running = False
        self.comm_system.unregister_agent(self.agent_name)
        self.logger.info("Security Monitor stopped")
    
    def _perform_security_checks(self):
        self.logger.debug("Performing security checks")
        
        self._check_authentication_logs()
        self._check_suspicious_processes()
        self._check_file_permissions()
    
    def _check_authentication_logs(self):
        auth_log_paths = [
            './logs/security.log',
            './logs/ai_manager.log',
        ]
        
        system_log_paths = [
            '/var/log/auth.log',
            '/var/log/secure',
        ]
        
        all_paths = auth_log_paths + system_log_paths
        
        for log_path in all_paths:
            if not os.path.exists(log_path):
                continue
                
            try:
                with open(log_path, 'r', encoding='utf-8', errors='ignore') as f:
                    lines = f.readlines()[-100:]
                
                for line in lines:
                    self._analyze_auth_line(line)
                    
            except PermissionError:
                self.logger.debug(f"No permission to read {log_path}")
            except Exception as e:
                self.logger.debug(f"Could not read {log_path}: {e}")
    
    def _analyze_auth_line(self, line: str):
        failed_patterns = [
            r'Failed password for (\w+) from ([\d\.]+)',
            r'authentication failure.*user=(\w+)',
            r'Invalid user (\w+) from ([\d\.]+)'
        ]
        
        for pattern in failed_patterns:
            match = re.search(pattern, line)
            if match:
                self._record_failed_login(line, match.groups())
                break
    
    def _record_failed_login(self, log_line: str, match_groups: tuple):
        timestamp = datetime.now()
        
        ip_address = 'unknown'
        username = 'unknown'
        
        if len(match_groups) >= 2:
            username = match_groups[0]
            ip_address = match_groups[1]
        elif len(match_groups) == 1:
            username = match_groups[0]
        
        event = {
            'timestamp': timestamp.isoformat(),
            'type': 'failed_login',
            'username': username,
            'ip_address': ip_address,
            'log_line': log_line.strip()
        }
        
        self._add_security_event(event)
        
        self.failed_login_attempts[ip_address].append(timestamp)
        
        recent_attempts = [
            t for t in self.failed_login_attempts[ip_address]
            if timestamp - t < timedelta(minutes=30)
        ]
        self.failed_login_attempts[ip_address] = recent_attempts
        
        if len(recent_attempts) >= self.max_failed_logins:
            self._send_security_alert(
                f"Multiple failed login attempts from {ip_address}",
                {
                    'ip_address': ip_address,
                    'username': username,
                    'attempts': len(recent_attempts),
                    'threshold': self.max_failed_logins
                },
                severity='critical'
            )
    
    def _check_suspicious_processes(self):
        try:
            import psutil
            
            suspicious_names = ['nc', 'ncat', 'netcat', 'cryptominer']
            
            for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
                try:
                    proc_name = proc.info['name'].lower()
                    
                    for suspicious in suspicious_names:
                        if suspicious in proc_name:
                            event = {
                                'timestamp': datetime.now().isoformat(),
                                'type': 'suspicious_process',
                                'process_name': proc.info['name'],
                                'pid': proc.info['pid'],
                                'cmdline': ' '.join(proc.info['cmdline'] or [])
                            }
                            
                            self._add_security_event(event)
                            self._send_security_alert(
                                f"Suspicious process detected: {proc.info['name']}",
                                event,
                                severity='warning'
                            )
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
                    
        except ImportError:
            pass
        except Exception as e:
            self.logger.error(f"Error checking processes: {e}")
    
    def _check_file_permissions(self):
        critical_paths = [
            '/srv/ai_system/configs/config.yaml',
            '/srv/ai_system/configs/'
        ]
        
        for path in critical_paths:
            if os.path.exists(path):
                try:
                    stat_info = os.stat(path)
                    mode = stat_info.st_mode
                    
                    world_readable = bool(mode & 0o004)
                    world_writable = bool(mode & 0o002)
                    
                    if world_writable:
                        event = {
                            'timestamp': datetime.now().isoformat(),
                            'type': 'insecure_permissions',
                            'path': path,
                            'issue': 'world_writable',
                            'permissions': oct(mode)
                        }
                        
                        self._add_security_event(event)
                        self._send_security_alert(
                            f"Insecure file permissions: {path}",
                            event,
                            severity='warning'
                        )
                except Exception as e:
                    self.logger.debug(f"Could not check permissions for {path}: {e}")
    
    def _add_security_event(self, event: Dict):
        self.security_events.append(event)
        
        if len(self.security_events) > self.max_events:
            self.security_events = self.security_events[-self.max_events:]
        
        self.logger.warning(f"Security event: {event['type']}")
    
    def _send_security_alert(self, message: str, details: Dict, severity: str = 'warning'):
        self.comm_system.send_message(
            self.agent_name,
            'ai_manager',
            'alert',
            {
                'level': severity,
                'message': message,
                'details': details,
                'alert_type': 'security',
                'timestamp': datetime.now().isoformat()
            },
            priority=1 if severity == 'critical' else 3
        )
    
    def _cleanup_old_events(self):
        cutoff_time = datetime.now() - timedelta(hours=24)
        
        for ip in list(self.failed_login_attempts.keys()):
            self.failed_login_attempts[ip] = [
                t for t in self.failed_login_attempts[ip]
                if t > cutoff_time
            ]
            
            if not self.failed_login_attempts[ip]:
                del self.failed_login_attempts[ip]
    
    def get_security_summary(self) -> Dict:
        recent_events = self.security_events[-100:]
        
        summary = {
            'total_events': len(self.security_events),
            'recent_events_count': len(recent_events),
            'by_type': defaultdict(int),
            'suspicious_ips': list(self.failed_login_attempts.keys())
        }
        
        for event in recent_events:
            summary['by_type'][event['type']] += 1
        
        return dict(summary)


if __name__ == "__main__":
    monitor = SecurityMonitor()
    print("✓ Security Monitor initialized")
    print("Running security checks for 5 seconds...")
    
    import threading
    thread = threading.Thread(target=monitor.start, daemon=True)
    thread.start()
    time.sleep(5)
    monitor.stop()
    
    summary = monitor.get_security_summary()
    print(f"✓ Security check completed")
    print(f"  Total events: {summary['total_events']}")
