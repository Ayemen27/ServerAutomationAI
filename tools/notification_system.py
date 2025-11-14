import smtplib
import requests
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime
import yaml
from pathlib import Path
from tools.logger import get_logger


class NotificationSystem:
    def __init__(self):
        self.logger = get_logger('notification_system')
        self.config = self._load_config()
        self.telegram_config = self.config.get('notifications', {}).get('telegram', {})
        self.email_config = self.config.get('notifications', {}).get('email', {})
        
    def _load_config(self):
        config_path = Path(__file__).parent.parent / 'configs' / 'config.yaml'
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                return yaml.safe_load(f)
        except Exception as e:
            self.logger.error(f"Failed to load config: {e}")
            return {}
    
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
    
    def _send_telegram(self, message):
        try:
            bot_token = self.telegram_config.get('bot_token')
            chat_id = self.telegram_config.get('chat_id')
            api_url = self.telegram_config.get('api_url', 'https://api.telegram.org/bot')
            
            if not bot_token or bot_token == 'YOUR_TELEGRAM_BOT_TOKEN_HERE':
                self.logger.warning("Telegram bot token not configured")
                return {'success': False, 'error': 'Bot token not configured'}
            
            url = f"{api_url}{bot_token}/sendMessage"
            payload = {
                'chat_id': chat_id,
                'text': message,
                'parse_mode': 'HTML'
            }
            
            timeout = self.telegram_config.get('timeout', 10)
            response = requests.post(url, json=payload, timeout=timeout)
            
            if response.status_code == 200:
                self.logger.info("Telegram notification sent successfully")
                return {'success': True, 'response': response.json()}
            else:
                self.logger.error(f"Telegram API error: {response.status_code}")
                return {'success': False, 'error': f"HTTP {response.status_code}"}
                
        except Exception as e:
            self.logger.error(f"Failed to send Telegram notification: {e}")
            return {'success': False, 'error': str(e)}
    
    def _send_email(self, subject, body):
        try:
            smtp_server = self.email_config.get('smtp_server')
            smtp_port = self.email_config.get('smtp_port', 587)
            sender_email = self.email_config.get('sender_email')
            sender_password = self.email_config.get('sender_password')
            recipient_emails = self.email_config.get('recipient_emails', [])
            
            if not sender_email or sender_email == 'your-email@gmail.com':
                self.logger.debug("Email sender not configured, skipping")
                return {'success': False, 'error': 'Email not configured'}
            
            if not sender_password or sender_password == 'your-app-password':
                self.logger.debug("Email password not configured, skipping")
                return {'success': False, 'error': 'Email password not configured'}
            
            if not recipient_emails or 'admin@example.com' in recipient_emails:
                self.logger.debug("Email recipients not configured, skipping")
                return {'success': False, 'error': 'Email recipients not configured'}
            
            msg = MIMEMultipart()
            msg['From'] = sender_email
            msg['To'] = ', '.join(recipient_emails)
            msg['Subject'] = subject
            
            msg.attach(MIMEText(body, 'plain'))
            
            use_tls = self.email_config.get('use_tls', True)
            timeout = self.email_config.get('timeout', 30)
            
            with smtplib.SMTP(smtp_server, smtp_port, timeout=timeout) as server:
                if use_tls:
                    server.starttls()
                server.login(sender_email, sender_password)
                server.send_message(msg)
            
            self.logger.info(f"Email notification sent to {len(recipient_emails)} recipients")
            return {'success': True, 'recipients': len(recipient_emails)}
            
        except Exception as e:
            self.logger.debug(f"Email notification skipped: {e}")
            return {'success': False, 'error': str(e)}
    
    def send_alert(self, alert_type, message, details=None):
        alert_message = f"🚨 ALERT: {alert_type}\n\n{message}"
        
        if details:
            alert_message += f"\n\nDetails:\n{details}"
        
        return self.send_notification(alert_message, level='alert')
    
    def send_critical_alert(self, message, details=None):
        return self.send_alert('CRITICAL', message, details)
    
    def send_warning_alert(self, message, details=None):
        return self.send_alert('WARNING', message, details)
    
    def send_info(self, message):
        return self.send_notification(message, level='info')


if __name__ == "__main__":
    notifier = NotificationSystem()
    print("✓ Notification system initialized")
    print("Note: Configure Telegram bot token and email settings in config.yaml to enable notifications")
