"""
Email notification job handler
"""

import asyncio
import logging
from typing import Dict, Any
from datetime import datetime, timezone

from ..consumer import JobHandler
from ..models import Message, JobResult, JobStatus

logger = logging.getLogger(__name__)


class EmailService:
    """Mock email service for demonstration"""
    
    def __init__(self):
        self.sent_emails = []  # For testing
        self.fail_rate = 0.1  # 10% failure rate for testing
    
    async def send_email(
        self,
        recipient: str,
        subject: str,
        template_name: str,
        template_data: Dict[str, Any],
        priority: str = "normal"
    ) -> bool:
        """
        Send an email (mock implementation)
        
        Args:
            recipient: Email address
            subject: Email subject
            template_name: Template to use
            template_data: Data for template
            priority: Priority level
            
        Returns:
            bool: True if email was sent successfully
        """
        # Simulate network delay
        delay = 0.1 if priority == "high" else 0.5
        await asyncio.sleep(delay)
        
        # Simulate occasional failures
        import random
        if random.random() < self.fail_rate:
            raise Exception(f"SMTP connection failed for {recipient}")
        
        # Log the email (in real implementation, this would send via SMTP)
        email_record = {
            "recipient": recipient,
            "subject": subject,
            "template_name": template_name,
            "template_data": template_data,
            "priority": priority,
            "sent_at": datetime.now(timezone.utc).isoformat()
        }
        
        self.sent_emails.append(email_record)
        logger.info(f"Email sent to {recipient}: {subject}")
        return True
    
    def get_sent_emails(self) -> list:
        """Get list of sent emails (for testing)"""
        return self.sent_emails.copy()
    
    def clear_sent_emails(self) -> None:
        """Clear sent emails list (for testing)"""
        self.sent_emails.clear()
    
    def set_fail_rate(self, rate: float) -> None:
        """Set failure rate for testing"""
        self.fail_rate = max(0.0, min(1.0, rate))


class EmailHandler(JobHandler):
    """Handler for email notification messages"""
    
    def __init__(self, email_service: EmailService = None):
        self.email_service = email_service or EmailService()
        logger.info("EmailHandler initialized")
    
    async def handle(self, message: Message) -> JobResult:
        """
        Handle email notification message
        
        Args:
            message: Email notification message
            
        Returns:
            JobResult: Result of email processing
        """
        start_time = datetime.now(timezone.utc)
        
        try:
            payload = message.payload
            
            # Validate required fields
            required_fields = ["recipient_email", "subject", "template_name", "template_data"]
            missing_fields = [field for field in required_fields if field not in payload]
            
            if missing_fields:
                error_msg = f"Missing required fields: {missing_fields}"
                logger.error(f"Email message {message.id} validation failed: {error_msg}")
                return JobResult(
                    message_id=message.id,
                    correlation_id=message.correlation_id,
                    status=JobStatus.FAILED,
                    error=error_msg,
                    processing_time_seconds=(datetime.now(timezone.utc) - start_time).total_seconds()
                )
            
            # Extract email data
            recipient_email = payload["recipient_email"]
            subject = payload["subject"]
            template_name = payload["template_name"]
            template_data = payload["template_data"]
            priority = payload.get("priority", "normal")
            
            # Validate email format (basic validation)
            if "@" not in recipient_email or "." not in recipient_email:
                error_msg = f"Invalid email address: {recipient_email}"
                logger.error(f"Email message {message.id} validation failed: {error_msg}")
                return JobResult(
                    message_id=message.id,
                    correlation_id=message.correlation_id,
                    status=JobStatus.FAILED,
                    error=error_msg,
                    processing_time_seconds=(datetime.now(timezone.utc) - start_time).total_seconds()
                )
            
            # Send email
            logger.info(f"Sending email to {recipient_email} with template {template_name}")
            
            success = await self.email_service.send_email(
                recipient=recipient_email,
                subject=subject,
                template_name=template_name,
                template_data=template_data,
                priority=priority
            )
            
            if success:
                processing_time = (datetime.now(timezone.utc) - start_time).total_seconds()
                logger.info(f"Email sent successfully for message {message.id} in {processing_time:.2f}s")
                
                return JobResult(
                    message_id=message.id,
                    correlation_id=message.correlation_id,
                    status=JobStatus.COMPLETED,
                    result={
                        "email_sent": True,
                        "recipient": recipient_email,
                        "template": template_name,
                        "priority": priority
                    },
                    processing_time_seconds=processing_time
                )
            else:
                error_msg = "Email service returned failure"
                logger.error(f"Email sending failed for message {message.id}: {error_msg}")
                return JobResult(
                    message_id=message.id,
                    correlation_id=message.correlation_id,
                    status=JobStatus.FAILED,
                    error=error_msg,
                    processing_time_seconds=(datetime.now(timezone.utc) - start_time).total_seconds()
                )
        
        except Exception as e:
            error_msg = f"Email handler error: {str(e)}"
            logger.error(f"Email handler failed for message {message.id}: {error_msg}")
            return JobResult(
                message_id=message.id,
                correlation_id=message.correlation_id,
                status=JobStatus.FAILED,
                error=error_msg,
                processing_time_seconds=(datetime.now(timezone.utc) - start_time).total_seconds()
            )
    
    def get_name(self) -> str:
        """Get handler name"""
        return "EmailHandler"


# Email templates for common use cases
EMAIL_TEMPLATES = {
    "order_confirmation": {
        "subject_template": "Order Confirmation - #{order_id}",
        "body_template": """
        Dear {customer_name},
        
        Thank you for your order! Your order #{order_id} has been confirmed.
        
        Order Details:
        - Total: ${amount} {currency}
        - Items: {item_count} items
        
        We'll send you updates as your order is processed.
        
        Best regards,
        The Team
        """
    },
    "user_welcome": {
        "subject_template": "Welcome to our platform, {username}!",
        "body_template": """
        Hi {username},
        
        Welcome to our platform! We're excited to have you join us.
        
        Your account has been created with email: {email}
        
        Get started by exploring our features and let us know if you need help.
        
        Best regards,
        The Team
        """
    },
    "password_reset": {
        "subject_template": "Password Reset Request",
        "body_template": """
        Hi there,
        
        We received a request to reset your password for {email}.
        
        Click the link below to reset your password:
        {reset_link}
        
        If you didn't request this, please ignore this email.
        
        Best regards,
        The Team
        """
    }
}
