from fastapi import APIRouter, Depends, Form, UploadFile, File, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional
from app.database import get_db
from app.auth import get_current_user
from app.models import User

router = APIRouter()

@router.post("/email")
async def send_email(
    to_email: str = Form(...),
    subject: str = Form(...),
    body_html: str = Form(...),
    name: Optional[str] = Form(None),
    mobile: Optional[str] = Form(None),
    cc: Optional[str] = Form(None),
    bcc: Optional[str] = Form(None),
    attachment: Optional[UploadFile] = File(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Mock endpoint to simulate sending an email.
    In a real-world scenario, this would integrate with AWS SES, SendGrid, etc., or push a task to Celery.
    """
    attachment_info = None
    if attachment:
        # Validate or read attachment
        attachment_info = {
            "filename": attachment.filename,
            "content_type": attachment.content_type,
            "size": attachment.size
        }
    
    # Mocking successful send
    return {
        "status": "success",
        "message": f"Email queued successfully to {to_email}",
        "details": {
            "to": to_email,
            "cc": cc,
            "bcc": bcc,
            "subject": subject,
            "has_attachment": attachment is not None,
            "attachment_info": attachment_info
        }
    }


@router.post("/whatsapp")
async def send_whatsapp(
    mobile: str = Form(...),
    message: str = Form(...),
    name: Optional[str] = Form(None),
    attachment: Optional[UploadFile] = File(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Mock endpoint to simulate sending a WhatsApp message.
    In a real-world scenario, this would integrate with WhatsApp Business API, Twilio, or Meta API.
    """
    attachment_info = None
    if attachment:
        # Validate or read attachment
        attachment_info = {
            "filename": attachment.filename,
            "content_type": attachment.content_type,
            "size": attachment.size
        }
    
    # Mocking successful send
    return {
        "status": "success",
        "message": f"WhatsApp message queued successfully to {mobile}",
        "details": {
            "mobile": mobile,
            "has_attachment": attachment is not None,
            "attachment_info": attachment_info
        }
    }
