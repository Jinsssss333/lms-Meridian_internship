import re
import asyncio
from typing import Dict, Any
from datetime import datetime
from loguru import logger

from app.database import AsyncSessionLocal
from app.models import Lead, LeadIdentity, StageEnum, StatusEnum, LeadTypeEnum
from app.pipeline.normalize_phone import normalize_phone
from app.pipeline.deduplication import find_deterministic_match, compute_fuzzy_duplicate_score

DISPOSABLE_DOMAINS = {"mailinator.com", "10minutemail.com", "guerrillamail.com", "test.com"}
DUMMY_PREFIXES = {"test", "dummy", "noreply"}

async def process_incoming_lead(raw_data: Dict[str, Any]):
    """
    7-step Ingestion Pipeline.
    """
    async with AsyncSessionLocal() as db:
        try:
            name = raw_data.get("name", "").strip().title()
            raw_phone = raw_data.get("phone", "").strip()
            raw_email = raw_data.get("email", "").strip().lower()
            source = raw_data.get("source", "Unknown")
            consent_timestamp = raw_data.get("consent_timestamp")
            consent_channel = raw_data.get("consent_channel")

            # Normalization
            phone_data = normalize_phone(raw_phone)
            phone_e164 = phone_data.get("normalized_value")
            
            # Step 1: Exact Duplicate Check
            existing = await find_deterministic_match(db, phone_e164=phone_e164, email_normalized=raw_email)
            if existing:
                logger.info(f"Duplicate found for {name} ({existing.id}). Blocking new record.")
                # Attach touchpoint logic here
                return {"status": "blocked", "reason": "exact_duplicate", "lead_id": str(existing.id)}

            # Step 2: Regex Validation
            if raw_email:
                if not re.match(r"[^@]+@[^@]+\.[^@]+", raw_email):
                    logger.warning(f"Invalid email regex: {raw_email}")
                    return {"status": "trash", "reason": "invalid_email"}
            if len(name) < 2 or re.search(r"[\d!@#$%^&*]", name):
                logger.warning(f"Invalid name regex: {name}")
                return {"status": "trash", "reason": "invalid_name"}
            if raw_phone and phone_data["parse_status"] == "invalid":
                logger.warning(f"Invalid phone: {raw_phone}")
                return {"status": "trash", "reason": "invalid_phone"}

            # Step 3: Disposable Email Block
            if raw_email:
                local_part, domain = raw_email.split('@', 1)
                if domain in DISPOSABLE_DOMAINS or local_part in DUMMY_PREFIXES:
                    logger.warning(f"Disposable email blocked: {raw_email}")
                    return {"status": "trash", "reason": "disposable_email"}

            # Step 4: Fuzzy Duplicate Scoring
            fuzzy_match, fuzzy_score = await compute_fuzzy_duplicate_score(db, name, phone_e164, raw_email)
            if fuzzy_score >= 90:
                logger.info(f"Fuzzy duplicate >= 90 for {name}. Sending to manual review.")
                # Add to manual review queue
                return {"status": "review_queue", "reason": "fuzzy_duplicate"}

            # Step 5: Completeness Check
            if not name or (not phone_e164 and not raw_email) or not source:
                logger.info("Missing mandatory fields. Sending to enrichment.")
                return {"status": "enrichment_queue", "reason": "incomplete_data"}

            # Step 6: Consent Check
            if not consent_timestamp or not consent_channel:
                logger.info("Missing consent. Holding in staging.")
                return {"status": "staging", "reason": "missing_consent"}

            # Step 7: Lead Scoring + Tier Routing
            lead_score = compute_initial_score(raw_data, phone_e164, raw_email)
            
            # Create Lead
            new_lead = Lead(
                name=name,
                current_stage=StageEnum.NEW,
                status=StatusEnum.ACTIVE,
                lead_type=LeadTypeEnum.PAID if raw_data.get("is_paid") else LeadTypeEnum.SELF_SOURCED,
                lead_score=lead_score,
                consent_timestamp=datetime.fromisoformat(consent_timestamp) if isinstance(consent_timestamp, str) else consent_timestamp,
                consent_channel=consent_channel
            )
            db.add(new_lead)
            await db.flush()
            
            # Add Identities
            if phone_e164:
                db.add(LeadIdentity(lead_id=new_lead.id, identity_type="phone_e164", raw_value=raw_phone, normalized_value=phone_e164))
            if raw_email:
                db.add(LeadIdentity(lead_id=new_lead.id, identity_type="email_normalized", raw_value=raw_email, normalized_value=raw_email))
                
            await db.commit()
            
            # TODO: Route to correct team queue
            return {"status": "success", "lead_id": str(new_lead.id)}

        except Exception as e:
            await db.rollback()
            logger.error(f"Ingestion failed: {e}")
            raise


def compute_initial_score(raw_data: Dict, phone_e164: str, email_normalized: str) -> int:
    score = 0
    source_weights = {
        "paid_ad": 30, "referral": 25, "organic_search": 20,
        "social": 15, "cold_import": 5, "Unknown": 0
    }
    score += source_weights.get(raw_data.get("source", "Unknown"), 0)
    if phone_e164: score += 20
    if email_normalized: score += 15
    if raw_data.get("company"): score += 10
    if raw_data.get("consent_timestamp"): score += 15
    if raw_data.get("message") and len(raw_data["message"]) > 30: score += 10
    return min(score, 100)
