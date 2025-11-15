import smtplib
import requests
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime
import yaml
import os
import time
from pathlib import Path
from typing import Dict, List, Optional, Any
from tools.logger import get_logger


class NotificationSystem:
    def __init__(self, secrets_manager=None):
        self.logger = get_logger('notification_system')
        
        if secrets_manager is None:
            try:
                from dev_platform.core.secrets_manager import get_secrets_manager
                secrets_manager = get_secrets_manager()
            except ImportError:
                self.logger.warning("SecretsManager not available, using environment variables only")
        
        self.secrets = secrets_manager
        self.config = self._load_config()
        
        self.telegram_config = self._build_telegram_config()
        self.email_config = self._build_email_config()
        
        self._validate_configs()
        
    def _load_config(self) -> Dict[str, Any]:
        """Load base configuration from config.yaml"""
        config_path = Path(__file__).parent.parent / 'configs' / 'config.yaml'
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                return yaml.safe_load(f)
        except Exception as e:
            self.logger.error(f"Failed to load config: {e}")
            return {}
    
    def _get_secret(self, key: str, default: Optional[str] = None) -> Optional[str]:
        """Get secret from SecretsManager or environment"""
        if self.secrets:
            return self.secrets.get(key, default)
        return os.getenv(key, default)
    
    def _safe_int(self, value: Any, default: int) -> int:
        """Safely convert value to int with fallback"""
        if value is None:
            return default
        try:
            return int(value)
        except (ValueError, TypeError):
            self.logger.warning(f"Invalid int value '{value}', using default {default}")
            return default
    
    def _build_telegram_config(self) -> Dict[str, Any]:
        """Build Telegram config from SecretsManager + config file"""
        base_config = self.config.get('notifications', {}).get('telegram', {})
        
        return {
            'enabled': base_config.get('enabled', False),
            'bot_token': self._get_secret('TELEGRAM_BOT_TOKEN', base_config.get('bot_token')),
            'chat_id': self._get_secret('TELEGRAM_CHAT_ID', base_config.get('chat_id')),
            'api_url': base_config.get('api_url', 'https://api.telegram.org/bot'),
            'timeout': self._safe_int(base_config.get('timeout'), 10),
            'retry_attempts': self._safe_int(base_config.get('retry_attempts'), 3)
        }
    
    def _build_email_config(self) -> Dict[str, Any]:
        """Build Email config from SecretsManager + config file"""
        base_config = self.config.get('notifications', {}).get('email', {})
        
        recipient_emails = base_config.get('recipient_emails', [])
        if isinstance(recipient_emails, list) and len(recipient_emails) > 0:
            resolved_recipients = []
            for email in recipient_emails:
                if email.startswith('${') and email.endswith('}'):
                    var_name = email[2:-1]
                    resolved_email = self._get_secret(var_name)
                    if resolved_email:
                        resolved_recipients.append(resolved_email)
                else:
                    resolved_recipients.append(email)
            recipient_emails = resolved_recipients
        
        email_port_str = self._get_secret('EMAIL_PORT', str(base_config.get('smtp_port', 587)))
        
        return {
            'enabled': base_config.get('enabled', False),
            'smtp_server': self._get_secret('EMAIL_HOST', base_config.get('smtp_server', '')),
            'smtp_port': self._safe_int(email_port_str, 587),
            'sender_email': self._get_secret('SMTP_USER', base_config.get('sender_email', '')),
            'sender_password': self._get_secret('SMTP_PASSWORD', base_config.get('sender_password', '')),
            'recipient_emails': recipient_emails,
            'use_tls': base_config.get('use_tls', True),
            'timeout': self._safe_int(base_config.get('timeout'), 30),
            'retry_attempts': self._safe_int(base_config.get('retry_attempts'), 3)
        }
    
    def _is_unresolved_placeholder(self, value: Optional[str]) -> bool:
        """Check if value is an unresolved ${...} placeholder"""
        if not value or not isinstance(value, str):
            return False
        return value.startswith('${') and value.endswith('}')
    
    def _is_invalid_credential(self, value: Optional[str], sentinels: List[str]) -> bool:
        """Check if credential is invalid (None, placeholder, or sentinel value)"""
        if not value:
            return True
        if self._is_unresolved_placeholder(value):
            return True
        return value in sentinels
    
    def _validate_configs(self):
        """Validate notification configurations and auto-disable on missing credentials"""
        if self.telegram_config.get('enabled'):
            bot_token = self.telegram_config.get('bot_token')
            chat_id = self.telegram_config.get('chat_id')
            
            if self._is_invalid_credential(bot_token, ['YOUR_TELEGRAM_BOT_TOKEN_HERE']):
                self.logger.warning(
                    "Telegram enabled but bot_token not configured or unresolved. "
                    "Set TELEGRAM_BOT_TOKEN in SecretsManager. Disabling Telegram."
                )
                self.telegram_config['enabled'] = False
            
            if self._is_invalid_credential(chat_id, ['YOUR_CHAT_ID_HERE']):
                self.logger.warning(
                    "Telegram enabled but chat_id not configured or unresolved. "
                    "Set TELEGRAM_CHAT_ID in SecretsManager. Disabling Telegram."
                )
                self.telegram_config['enabled'] = False
        
        if self.email_config.get('enabled'):
            smtp_server = self.email_config.get('smtp_server')
            sender_email = self.email_config.get('sender_email')
            sender_password = self.email_config.get('sender_password')
            recipient_emails = self.email_config.get('recipient_emails', [])
            
            if self._is_invalid_credential(smtp_server, []):
                self.logger.warning(
                    "Email enabled but SMTP server not configured or unresolved. "
                    "Set EMAIL_HOST in SecretsManager. Disabling Email."
                )
                self.email_config['enabled'] = False
            
            if self._is_invalid_credential(sender_email, ['your-email@gmail.com']):
                self.logger.warning(
                    "Email enabled but sender email not configured or unresolved. "
                    "Set SMTP_USER in SecretsManager. Disabling Email."
                )
                self.email_config['enabled'] = False
            
            if self._is_invalid_credential(sender_password, ['your-app-password']):
                self.logger.warning(
                    "Email enabled but sender password not configured or unresolved. "
                    "Set SMTP_PASSWORD in SecretsManager. Disabling Email."
                )
                self.email_config['enabled'] = False
            
            if not recipient_emails or 'admin@example.com' in recipient_emails:
                self.logger.warning(
                    "Email enabled but recipients not configured properly. "
                    "Set SUPPORT_EMAIL in SecretsManager. Disabling Email."
                )
                self.email_config['enabled'] = False
    
    def send_notification(self, message, level='info', channels=None):
        if channels is None:
            channels = ['telegram', 'email']
        
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        formatted_message = f"[{level.upper()}] {timestamp}\n{message}"
        
        results = {}
        
        if 'telegram' in channels and self.telegram_config.get('enabled', False):
            results['telegram'] = self._send_telegram(formatted_message)
        
        if 'email' in channels and self.email_config.get('enabled', False):
            results['email'] = self._send_email(f"{level.upper()}: System Alert", formatted_message)
        
        return results
    
    def _send_telegram(self, message: str) -> Dict[str, Any]:
        """Send Telegram notification with retry logic"""
        if not self.telegram_config.get('enabled'):
            self.logger.debug("Telegram notifications disabled")
            return {'success': False, 'error': 'Telegram disabled'}
        
        bot_token = self.telegram_config.get('bot_token')
        chat_id = self.telegram_config.get('chat_id')
        api_url = self.telegram_config.get('api_url', 'https://api.telegram.org/bot')
        timeout = self.telegram_config.get('timeout', 10)
        retry_attempts = self.telegram_config.get('retry_attempts', 3)
        
        url = f"{api_url}{bot_token}/sendMessage"
        payload = {
            'chat_id': chat_id,
            'text': message,
            'parse_mode': 'HTML'
        }
        
        last_error = None
        for attempt in range(retry_attempts):
            try:
                response = requests.post(url, json=payload, timeout=timeout)
                
                if response.status_code == 200:
                    self.logger.info(f"Telegram notification sent successfully (attempt {attempt + 1})")
                    return {'success': True, 'response': response.json(), 'attempt': attempt + 1}
                else:
                    last_error = f"HTTP {response.status_code}: {response.text}"
                    self.logger.warning(f"Telegram API error (attempt {attempt + 1}): {last_error}")
                    
            except Exception as e:
                last_error = str(e)
                self.logger.warning(f"Telegram send failed (attempt {attempt + 1}): {e}")
            
            if attempt < retry_attempts - 1:
                backoff_time = 2 ** attempt
                self.logger.debug(f"Retrying in {backoff_time}s...")
                time.sleep(backoff_time)
        
        self.logger.error(f"Failed to send Telegram notification after {retry_attempts} attempts: {last_error}")
        return {'success': False, 'error': last_error, 'attempts': retry_attempts}
    
    def _send_email(self, subject: str, body: str) -> Dict[str, Any]:
        """Send email notification with retry logic"""
        if not self.email_config.get('enabled'):
            self.logger.debug("Email notifications disabled")
            return {'success': False, 'error': 'Email disabled'}
        
        smtp_server = str(self.email_config.get('smtp_server', ''))
        smtp_port = self.email_config.get('smtp_port', 587)
        sender_email = str(self.email_config.get('sender_email', ''))
        sender_password = str(self.email_config.get('sender_password', ''))
        recipient_emails = self.email_config.get('recipient_emails', [])
        use_tls = self.email_config.get('use_tls', True)
        timeout = self.email_config.get('timeout', 30)
        retry_attempts = self.email_config.get('retry_attempts', 3)
        
        if not smtp_server or not sender_email or not sender_password:
            return {'success': False, 'error': 'Email configuration incomplete'}
        
        msg = MIMEMultipart()
        msg['From'] = sender_email
        msg['To'] = ', '.join(recipient_emails)
        msg['Subject'] = subject
        msg.attach(MIMEText(body, 'plain'))
        
        last_error = None
        for attempt in range(retry_attempts):
            try:
                with smtplib.SMTP(smtp_server, smtp_port, timeout=timeout) as server:
                    if use_tls:
                        server.starttls()
                    server.login(sender_email, sender_password)
                    server.send_message(msg)
                
                self.logger.info(f"Email sent to {len(recipient_emails)} recipients (attempt {attempt + 1})")
                return {'success': True, 'recipients': len(recipient_emails), 'attempt': attempt + 1}
                
            except Exception as e:
                last_error = str(e)
                self.logger.warning(f"Email send failed (attempt {attempt + 1}): {e}")
            
            if attempt < retry_attempts - 1:
                backoff_time = 2 ** attempt
                self.logger.debug(f"Retrying in {backoff_time}s...")
                time.sleep(backoff_time)
        
        self.logger.error(f"Failed to send email after {retry_attempts} attempts: {last_error}")
        return {'success': False, 'error': last_error, 'attempts': retry_attempts}
    
    def send_alert(self, alert_type: str, message: str, details: Optional[str] = None) -> Dict[str, Any]:
        """Send alert notification"""
        alert_message = f"🚨 ALERT: {alert_type}\n\n{message}"
        
        if details:
            alert_message += f"\n\nDetails:\n{details}"
        
        return self.send_notification(alert_message, level='alert')
    
    def send_critical_alert(self, message: str, details: Optional[str] = None) -> Dict[str, Any]:
        """Send critical alert"""
        return self.send_alert('CRITICAL', message, details)
    
    def send_warning_alert(self, message: str, details: Optional[str] = None) -> Dict[str, Any]:
        """Send warning alert"""
        return self.send_alert('WARNING', message, details)
    
    def send_info(self, message: str) -> Dict[str, Any]:
        """Send info notification"""
        return self.send_notification(message, level='info')
    
    def health_check(self, quick: bool = False) -> Dict[str, Any]:
        """Check health of notification channels
        
        Args:
            quick: If True, use shorter timeouts (2s) to avoid blocking
        
        Returns:
            Dict with channel status and details
        """
        results = {
            'telegram': {'available': False, 'error': None},
            'email': {'available': False, 'error': None}
        }
        
        check_timeout = 2 if quick else 5
        
        if self.telegram_config.get('enabled'):
            try:
                bot_token = self.telegram_config.get('bot_token')
                api_url = self.telegram_config.get('api_url', 'https://api.telegram.org/bot')
                
                url = f"{api_url}{bot_token}/getMe"
                response = requests.get(url, timeout=check_timeout)
                
                if response.status_code == 200:
                    results['telegram']['available'] = True
                    bot_info = response.json().get('result', {})
                    results['telegram']['bot_name'] = bot_info.get('username')
                else:
                    results['telegram']['error'] = f"HTTP {response.status_code}"
                    
            except requests.Timeout:
                results['telegram']['error'] = 'Timeout'
            except Exception as e:
                results['telegram']['error'] = str(e)
        else:
            results['telegram']['error'] = 'Disabled'
        
        if self.email_config.get('enabled'):
            try:
                smtp_server = str(self.email_config.get('smtp_server', ''))
                smtp_port = self.email_config.get('smtp_port', 587)
                
                if not smtp_server:
                    results['email']['error'] = 'SMTP server not configured'
                    return results
                
                with smtplib.SMTP(smtp_server, smtp_port, timeout=check_timeout) as server:
                    server.ehlo()
                    if self.email_config.get('use_tls', True):
                        server.starttls()
                        server.ehlo()
                    results['email']['available'] = True
                    results['email']['server'] = smtp_server
                    
            except smtplib.SMTPException as e:
                results['email']['error'] = f'SMTP: {str(e)}'
            except Exception as e:
                results['email']['error'] = str(e)
        else:
            results['email']['error'] = 'Disabled'
        
        return results
    
    def dispatch(self, message: str, level: str = 'info', channels: Optional[List[str]] = None) -> Dict[str, Any]:
        """Unified dispatch API for sending notifications
        
        Args:
            message: The message to send
            level: Severity level (info, warning, alert, critical)
            channels: List of channels to use (telegram, email) or None for all
        
        Returns:
            Dict with results for each channel
        """
        return self.send_notification(message, level=level, channels=channels)


if __name__ == "__main__":
    notifier = NotificationSystem()
    print("✓ Notification system initialized")
    print("Note: Configure Telegram bot token and email settings in config.yaml to enable notifications")
