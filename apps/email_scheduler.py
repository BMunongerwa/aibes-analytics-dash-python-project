"""
Background email scheduler for automated report generation and emailing.
Uses APScheduler to run scheduled tasks in the background.
"""

import logging
import threading
import time
from datetime import datetime, timedelta
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger
import sqlite3
from sqlalchemy import create_engine, text
import os

logger = logging.getLogger(__name__)

class EmailScheduler:
    """Manages background email automation tasks using APScheduler"""
    
    def __init__(self, db_connection_string=None):
        """Initialize the email scheduler
        
        Args:
            db_connection_string: Connection string to main database for reading automation config
        """
        self.db_connection_string = db_connection_string
        self.scheduler = None
        self.is_running = False
        self.lock = threading.Lock()
        logger.info("EmailScheduler initialized")
    
    def start(self):
        """Start the background scheduler"""
        with self.lock:
            if self.is_running:
                logger.warning("Scheduler already running, skipping restart")
                return

            if not self.db_connection_string:
                logger.warning("No database connection string provided to EmailScheduler; scheduler will not start")
                return
            
            try:
                self.scheduler = BackgroundScheduler()
                
                # Add job to check and run automations every minute
                self.scheduler.add_job(
                    self._check_and_execute_automations,
                    trigger=IntervalTrigger(minutes=1),
                    id='email_automation_check',
                    name='Check and execute email automations',
                    misfire_grace_time=300  # Allow 5 minutes grace period for missed runs
                )
                
                self.scheduler.start()
                self.is_running = True
                logger.info("✅ Email scheduler started - checking automations every minute")
                
            except Exception as e:
                logger.error(f"❌ Failed to start scheduler: {e}", exc_info=True)
                self.is_running = False
    
    def stop(self):
        """Stop the background scheduler gracefully"""
        with self.lock:
            if not self.is_running:
                logger.warning("Scheduler not running, nothing to stop")
                return
            
            try:
                if self.scheduler:
                    self.scheduler.shutdown(wait=True)
                    logger.info("✅ Email scheduler stopped gracefully")
                self.is_running = False
            except Exception as e:
                logger.error(f"❌ Error stopping scheduler: {e}", exc_info=True)
    
    def _check_and_execute_automations(self):
        """Background job: Check for due automations and execute them"""
        try:
            if not self.db_connection_string:
                logger.debug("No database connection, skipping automation check")
                return
            
            engine = create_engine(self.db_connection_string)
            current_time = datetime.now()
            
            # Import here to avoid circular imports
            from apps.reports import get_email_automation_manager
            
            automation_manager = get_email_automation_manager()
            if not automation_manager:
                logger.debug("Automation manager not initialized")
                engine.dispose()
                return
            
            # Check and recover any missed schedules
            logger.info(f"⏰ [SCHEDULER CHECK] Time: {current_time.strftime('%Y-%m-%d %H:%M:%S')} - Checking for due automations...")
            
            results = automation_manager.check_and_recover_missed_schedules(engine)
            
            # Log summary of check
            if results['recovered'] > 0 or results['errors'] > 0:
                logger.info(f"✅ [SCHEDULER CHECK] Processed: {results['recovered']} executed, {results['errors']} failed")
            else:
                logger.debug(f"[SCHEDULER CHECK] No automations were due at {current_time.strftime('%H:%M:%S')}")
            
            engine.dispose()
            
        except Exception as e:
            logger.error(f"❌ Error in automation check: {e}", exc_info=True)
    
    def trigger_automation_now(self, automation_id):
        """Manually trigger an automation to run immediately
        
        Args:
            automation_id: ID of the automation to trigger
            
        Returns:
            tuple: (success: bool, message: str)
        """
        try:
            if not self.db_connection_string:
                return False, "No database connection available"
            
            engine = create_engine(self.db_connection_string)
            
            # Fetch automation config
            with engine.connect() as conn:
                query = """
                    SELECT id, frequency, report_type, recipient_emails, email_subject, 
                           email_message, next_scheduled_date, schedule_time, is_active
                    FROM aibes_analysis_email_automation
                    WHERE id = :id
                """
                result = conn.execute(text(query), {'id': automation_id}).fetchone()
            
            if not result:
                engine.dispose()
                return False, f"Automation {automation_id} not found"
            
            # Map result to dict
            automation_data = {
                'frequency': result[1],
                'report_type': result[2],
                'recipient_emails': result[3],
                'email_subject': result[4],
                'email_message': result[5],
                'next_scheduled_date': result[6]
            }
            
            # Execute automation
            from apps.reports import get_email_automation_manager
            automation_manager = get_email_automation_manager()
            
            success, message = automation_manager.generate_and_send_automation_report(
                automation_id, automation_data
            )
            
            if success:
                # Update next schedule
                automation_manager._calculate_and_update_next_schedule(
                    engine, automation_id, automation_data['frequency']
                )
            
            engine.dispose()
            return success, message
            
        except Exception as e:
            logger.error(f"Error triggering automation {automation_id}: {e}", exc_info=True)
            return False, str(e)
    
    def get_scheduler_status(self):
        """Get current scheduler status
        
        Returns:
            dict: Status information
        """
        if self.scheduler and self.is_running:
            jobs = self.scheduler.get_jobs()
            return {
                'is_running': True,
                'next_job_run': jobs[0].next_run_time if jobs else None,
                'job_count': len(jobs)
            }
        return {
            'is_running': False,
            'next_job_run': None,
            'job_count': 0
        }


# Global scheduler instance
_email_scheduler_instance = None


def initialize_email_scheduler(db_connection_string):
    """Initialize and start the global email scheduler
    
    Args:
        db_connection_string: Connection string to main database
        
    Returns:
        EmailScheduler: The initialized scheduler instance
    """
    global _email_scheduler_instance
    try:
        if _email_scheduler_instance and _email_scheduler_instance.is_running:
            logger.info("Email scheduler already initialized and running")
            return _email_scheduler_instance

        if not db_connection_string:
            logger.warning("Email scheduler initialization delayed: no DB connection string provided")
            return None

        _email_scheduler_instance = EmailScheduler(db_connection_string)
        _email_scheduler_instance.start()
        logger.info("✅ Email scheduler initialized and started")
        return _email_scheduler_instance
    except Exception as e:
        logger.error(f"❌ Failed to initialize email scheduler: {e}", exc_info=True)
        return None


def get_email_scheduler():
    """Get the global email scheduler instance
    
    Returns:
        EmailScheduler: The scheduler instance, or None if not initialized
    """
    global _email_scheduler_instance
    return _email_scheduler_instance


def stop_email_scheduler():
    """Stop the global email scheduler gracefully"""
    global _email_scheduler_instance
    if _email_scheduler_instance:
        _email_scheduler_instance.stop()
        _email_scheduler_instance = None
        logger.info("✅ Email scheduler stopped")
