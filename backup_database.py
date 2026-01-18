"""
Automated Database Backup System
Runs daily backups with retention policy

Usage:
    python backup_database.py             # Manual backup
    python backup_database.py --schedule  # Run as scheduled job
"""

import os
import shutil
import logging
from datetime import datetime, timedelta
from pathlib import Path

logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] %(message)s')
logger = logging.getLogger(__name__)

class DatabaseBackup:
    def __init__(self, db_path="backend/prod_trading.db", backup_dir="backups/database"):
        self.db_path = Path(db_path)
        self.backup_dir = Path(backup_dir)
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        
        # Retention policy
        self.retention_days = 30
        
    def create_backup(self):
        """Create a timestamped backup of the database"""
        try:
            if not self.db_path.exists():
                logger.error(f"❌ Database not found: {self.db_path}")
                return False
            
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_name = f"prod_trading_backup_{timestamp}.db"
            backup_path = self.backup_dir / backup_name
            
            # Copy database
            shutil.copy2(self.db_path, backup_path)
            
            file_size = backup_path.stat().st_size / 1024  # KB
            logger.info(f"✅ Backup created: {backup_name} ({file_size:.2f} KB)")
            
            # Also create a "latest" symlink/copy
            latest_path = self.backup_dir / "latest_backup.db"
            if latest_path.exists():
                latest_path.unlink()
            shutil.copy2(backup_path, latest_path)
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Backup failed: {e}")
            return False
    
    def cleanup_old_backups(self):
        """Remove backups older than retention period"""
        try:
            cutoff_date = datetime.now() - timedelta(days=self.retention_days)
            removed_count = 0
            
            for backup_file in self.backup_dir.glob("prod_trading_backup_*.db"):
                # Extract timestamp from filename
                try:
                    timestamp_str = backup_file.stem.split('_')[-2] + '_' + backup_file.stem.split('_')[-1]
                    file_date = datetime.strptime(timestamp_str, "%Y%m%d_%H%M%S")
                    
                    if file_date < cutoff_date:
                        backup_file.unlink()
                        removed_count += 1
                        logger.info(f"🗑️  Removed old backup: {backup_file.name}")
                except (ValueError, IndexError):
                    logger.warning(f"⚠️  Skipping file with invalid name: {backup_file.name}")
            
            if removed_count > 0:
                logger.info(f"✅ Cleaned up {removed_count} old backup(s)")
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Cleanup failed: {e}")
            return False
    
    def list_backups(self):
        """List all available backups"""
        backups = sorted(self.backup_dir.glob("prod_trading_backup_*.db"), reverse=True)
        
        if not backups:
            logger.info("No backups found")
            return []
        
        logger.info(f"\n📦 Available Backups ({len(backups)}):")
        logger.info("-" * 60)
        
        for backup in backups:
            size = backup.stat().st_size / 1024
            timestamp_str = backup.stem.split('_')[-2] + '_' + backup.stem.split('_')[-1]
            try:
                file_date = datetime.strptime(timestamp_str, "%Y%m%d_%H%M%S")
                date_str = file_date.strftime("%Y-%m-%d %H:%M:%S")
            except:
                date_str = "Unknown"
            
            logger.info(f"  {backup.name:50s} | {size:8.2f} KB | {date_str}")
        
        logger.info("-" * 60)
        return backups
    
    def restore_backup(self, backup_name):
        """Restore database from a specific backup"""
        try:
            backup_path = self.backup_dir / backup_name
            
            if not backup_path.exists():
                logger.error(f"❌ Backup not found: {backup_name}")
                return False
            
            # Create safety backup of current DB before restore
            safety_backup = self.db_path.parent / f"pre_restore_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
            if self.db_path.exists():
                shutil.copy2(self.db_path, safety_backup)
                logger.info(f"🔒 Safety backup created: {safety_backup.name}")
            
            # Restore
            shutil.copy2(backup_path, self.db_path)
            logger.info(f"✅ Database restored from: {backup_name}")
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Restore failed: {e}")
            return False
    
    def run_scheduled_backup(self):
        """Run scheduled backup with cleanup"""
        logger.info("🔄 Running scheduled database backup...")
        
        success = self.create_backup()
        if success:
            self.cleanup_old_backups()
            
            # Send Telegram notification
            try:
                from notifications import send_telegram_message
                backup_count = len(list(self.backup_dir.glob("prod_trading_backup_*.db")))
                send_telegram_message(
                    f"✅ Database Backup Complete\n"
                    f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
                    f"Total Backups: {backup_count}\n"
                    f"Retention: {self.retention_days} days"
                )
            except Exception as e:
                logger.warning(f"Could not send Telegram notification: {e}")
        
        return success


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description="Database Backup Manager")
    parser.add_argument('--schedule', action='store_true', help='Run scheduled backup with cleanup')
    parser.add_argument('--list', action='store_true', help='List all backups')
    parser.add_argument('--restore', type=str, help='Restore from specific backup', metavar='BACKUP_NAME')
    
    args = parser.parse_args()
    
    backup_manager = DatabaseBackup()
    
    if args.schedule:
        backup_manager.run_scheduled_backup()
    elif args.list:
        backup_manager.list_backups()
    elif args.restore:
        confirmation = input(f"⚠️  Restore database from '{args.restore}'? This will overwrite current data. (yes/no): ")
        if confirmation.lower() == 'yes':
            backup_manager.restore_backup(args.restore)
        else:
            logger.info("Restore cancelled")
    else:
        # Default: manual backup
        backup_manager.create_backup()
        backup_manager.list_backups()


if __name__ == "__main__":
    main()
