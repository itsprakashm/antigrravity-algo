"""
Emergency Kill Switch
Provides manual override to halt all trading immediately
"""

import logging
import os
from datetime import datetime
from models import TradeInfo, db
from notifications import send_telegram_message

logger = logging.getLogger(__name__)


class EmergencyKillSwitch:
    """
    Emergency stop mechanism for immediate trading halt
    """
    
    def __init__(self, kill_switch_file="EMERGENCY_STOP.flag"):
        self.kill_switch_file = kill_switch_file
        self.is_activated = False
        
    def check(self):
        """
        Check if emergency kill switch is activated
        
        Returns:
            (bool, str): (can_continue, reason)
        """
        if os.path.exists(self.kill_switch_file):
            if not self.is_activated:
                # First time detection
                self.is_activated = True
                logger.critical("🚨 EMERGENCY KILL SWITCH ACTIVATED")
                
                # Send alert
                try:
                    msg = (f"🚨 *EMERGENCY STOP ACTIVATED*\n"
                           f"All trading halted immediately\n"
                           f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
                           f"Action: Close all positions manually")
                    send_telegram_message(msg)
                except Exception as e:
                    logger.error(f"Failed to send kill switch alert: {e}")
            
            return False, "EMERGENCY_STOP_ACTIVE"
        
        # Reset flag if file removed
        if self.is_activated and not os.path.exists(self.kill_switch_file):
            self.is_activated = False
            logger.info("✅ Emergency kill switch deactivated")
            
            try:
                msg = (f"✅ *EMERGENCY STOP DEACTIVATED*\n"
                       f"Trading can resume\n"
                       f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
                send_telegram_message(msg)
            except Exception as e:
                logger.error(f"Failed to send reactivation alert: {e}")
        
        return True, "OK"
    
    def activate(self, reason="MANUAL_TRIGGER"):
        """
        Activate emergency kill switch
        
        Args:
            reason: Reason for activation
        """
        try:
            with open(self.kill_switch_file, 'w') as f:
                f.write(f"ACTIVATED: {datetime.now()}\n")
                f.write(f"REASON: {reason}\n")
            
            self.is_activated = True
            logger.critical(f"🚨 EMERGENCY KILL SWITCH ACTIVATED: {reason}")
            
            # Send alert
            msg = (f"🚨 *EMERGENCY STOP ACTIVATED*\n"
                   f"Reason: {reason}\n"
                   f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
                   f"⚠️ CLOSE ALL POSITIONS MANUALLY")
            send_telegram_message(msg)
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to activate kill switch: {e}")
            return False
    
    def deactivate(self):
        """
        Deactivate emergency kill switch
        """
        try:
            if os.path.exists(self.kill_switch_file):
                os.remove(self.kill_switch_file)
                self.is_activated = False
                logger.info("✅ Emergency kill switch deactivated")
                
                msg = (f"✅ *EMERGENCY STOP DEACTIVATED*\n"
                       f"Trading can resume\n"
                       f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
                send_telegram_message(msg)
                
                return True
            else:
                logger.warning("Kill switch file not found")
                return False
                
        except Exception as e:
            logger.error(f"Failed to deactivate kill switch: {e}")
            return False
    
    def get_status(self):
        """
        Get current kill switch status
        
        Returns:
            dict: Status information
        """
        is_active = os.path.exists(self.kill_switch_file)
        
        status = {
            'active': is_active,
            'file_exists': is_active,
            'file_path': os.path.abspath(self.kill_switch_file)
        }
        
        if is_active:
            try:
                with open(self.kill_switch_file, 'r') as f:
                    status['content'] = f.read()
            except Exception as e:
                status['error'] = str(e)
        
        return status


# Global instance
kill_switch = EmergencyKillSwitch()
