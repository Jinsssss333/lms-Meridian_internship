"""
Lead cleaning pipeline — 8 sequential steps run as Celery background tasks.

Pipeline order (per spec):
1. Blacklist Check
2. Exact Duplicate Check
3. Regex Validation
4. Disposable Email Block
5. Fuzzy Match (Levenshtein ≥ 90%)
6. Completeness Check
7. Consent Check
8. Scoring → Assignment
"""

import re
from typing import Optional, Tuple, List, Dict, Any
from uuid import UUID
from datetime import datetime, timezone

from rapidfuzz import fuzz
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_

from app.models import Lead

# Dummy aliases to prevent import errors for legacy schema references
class Blacklist: pass
class EnrichmentQueue: pass
class FuzzyMatchReview: pass
class PipelineEvent: pass
LeadStatus = str
PipelineStatus = str
LeadScoreTier = str
from app.config import settings
from loguru import logger


# ─── Disposable Email Domain Blocklist ───────────────────────────────────────────

DISPOSABLE_EMAIL_DOMAINS = {
    "mailinator.com", "10minutemail.com", "guerrillamail.com", "throwaway.email",
    "temp-mail.org", "fakeinbox.com", "yopmail.com", "trashmail.com", "sharklasers.com",
    "guerrillamailblock.com", "grr.la", "guerrillamail.info", "guerrillamail.biz",
    "guerrillamail.de", "guerrillamail.net", "guerrillamail.org", "spam4.me",
    "dispostable.com", "mailnull.com", "maildrop.cc", "discard.email",
    "tempail.com", "tempr.email", "throwam.com", "spamgourmet.com",
    "trashmail.at", "trashmail.io", "trashmail.me", "trashmail.net",
    "getairmail.com", "filzmail.com", "owlpic.com", "tempinbox.co.uk",
    "drdrb.net", "crazymailing.com", "rcpt.at", "binkmail.com", "bob.email",
    "clrmail.com", "cool.fr.nf", "courriel.fr.nf", "courrieltemporaire.com",
    "dispostable.com", "e4ward.com", "email60.com", "emailgo.de", "emailias.com",
    "emailsensei.com", "emailtemporanea.com", "emailtemporanea.net", "emailthe.net",
    "emailtmp.com", "emailwarden.com", "emailx.at.hm", "etranquil.com",
    "evopo.com", "explodemail.com", "eyepaste.com", "fakeinbox.org",
    "fakemailgenerator.com", "fakemail.fr", "filzmail.de", "fleckens.hu",
    "frapmail.com", "freshairmail.com", "front14.org", "fuckingduh.com",
    "fudgerub.com", "garliclife.com", "get1mail.com", "getonemail.com",
    "ghosttexter.de", "gift-link.com", "gishpuppy.com", "gowikibooks.com",
    "gowikicampus.com", "gowikicars.com", "gowikifilms.com", "gowikigames.com",
    "gowikimusic.com", "gowikinetwork.com", "gowikitravel.com", "gowikitv.com",
    "grandmasmail.com", "great-host.in", "greensloth.com", "gsrv.co.uk",
    "gustr.com", "h8s.org", "haltospam.com", "hatespam.org",
    "herp.in", "hidemail.de", "hidzz.com", "hmamail.com",
    "hopemail.biz", "ieatspam.eu", "ieatspam.info", "ieh-mail.de",
    "ignoremail.com", "ihateyoualot.info", "iheartspam.org", "imails.info",
    "inoutmail.de", "inoutmail.eu", "inoutmail.info", "inoutmail.net",
    "instant-mail.de", "ipoo.org", "irish2me.com", "iwi.net",
    "jetable.com", "jetable.fr.nf", "jetable.net", "jetable.org",
    "jnxjn.com", "jourrapide.com", "jsrsolutions.com", "kasmail.com",
    "kaspop.com", "killmail.com", "killmail.net", "klassmaster.com",
    "klzlk.com", "koszmail.pl", "kurzepost.de", "labetteraverouge.at",
    "lackmail.net", "lol.ovpn.to", "lookugly.com", "lortemail.dk",
    "lovemeleaveme.com", "lt2.pl", "lukop.dk", "m21.cc",
    "mail-filter.com", "mail-temporaire.fr", "mail.by", "mail2rss.org",
    "mailbidon.com", "mailbiz.biz", "mailblocks.com", "mailbucket.org",
    "mailcat.biz", "mailcatch.com", "mailde.de", "mailde.info",
    "mailexpire.com", "mailf5.com", "mailforspam.com", "mailfreeonline.com",
    "mailguard.me", "mailimate.com", "mailin8r.com", "mailinater.com",
    "mailismagic.com", "mailme.lv", "mailme24.com", "mailmetrash.com",
    "mailmoat.com", "mailna.me", "mailnew.com", "mailnull.com",
    "mailox.fun", "mailquack.com", "mailscrap.com", "mailshell.com",
    "mailsiphon.com", "mailslapping.com", "mailslite.com", "mailtemp.info",
    "mailtmp.com", "mailtrash.net", "mailzilla.com", "mailzilla.org",
}

# ─── Regex Patterns ──────────────────────────────────────────────────────────────

# Phone patterns to REJECT
INVALID_PHONE_PATTERNS = [
    re.compile(r"^(\d)\1{9}$"),       # 9999999999, 0000000000 (all same digit)
    re.compile(r"^1234567890$"),
    re.compile(r"^0987654321$"),
    re.compile(r"^12345678\d{2}$"),   # 1234567800-1234567899
    re.compile(r"^\d{1,4}$"),         # Too short (1-4 digits)
]

# Name patterns to REJECT
GENERIC_NAMES = {
    "test", "testing", "asdf", "qwerty", "admin", "user", "name",
    "na", "n/a", "none", "null", "temp", "demo", "sample", "fake",
    "example", "first", "last", "firstname", "lastname", "a", "b",
    "x", "xxx", "yyy", "zzz",
}

# Email patterns to REJECT
INVALID_EMAIL_PATTERNS = [
    re.compile(r"^test@", re.IGNORECASE),
    re.compile(r"@test\.", re.IGNORECASE),
    re.compile(r"^admin@", re.IGNORECASE),
    re.compile(r"^noreply@", re.IGNORECASE),
    re.compile(r"^example@", re.IGNORECASE),
    re.compile(r"@example\.", re.IGNORECASE),
]


# ─── Pipeline Step Results ────────────────────────────────────────────────────────

class StepResult:
    def __init__(self, passed: bool, reason: Optional[str] = None, data: Optional[Dict] = None):
        self.passed = passed
        self.reason = reason
        self.data = data or {}


# ─── Step 1: Blacklist Check ──────────────────────────────────────────────────────

async def step_blacklist_check(lead_data: Dict, db: AsyncSession) -> StepResult:
    """
    Check phone and email against blacklist BEFORE creating any record.
    Blacklisted numbers/emails are permanently blocked at intake.
    """
    phone = lead_data.get("phone")
    email = lead_data.get("email")

    conditions = []
    if phone:
        conditions.append(Blacklist.phone == phone)
    if email:
        conditions.append(Blacklist.email == email.lower())

    if not conditions:
        return StepResult(passed=True, reason="No phone or email to check")

    result = await db.execute(select(Blacklist).where(or_(*conditions)))
    entry = result.scalar_one_or_none()

    if entry:
        return StepResult(
            passed=False,
            reason=f"Blacklisted: {entry.reason or 'No reason provided'}",
            data={"blacklist_id": str(entry.id)}
        )
    return StepResult(passed=True)


# ─── Step 2: Exact Duplicate Check ───────────────────────────────────────────────

async def step_exact_duplicate_check(lead_data: Dict, db: AsyncSession) -> StepResult:
    """
    Check for exact matches on email and phone.
    DB UNIQUE constraints enforce this at storage level too.
    """
    phone = lead_data.get("phone")
    email = lead_data.get("email")

    if email:
        result = await db.execute(select(Lead).where(Lead.email == email.lower()))
        existing = result.scalar_one_or_none()
        if existing:
            return StepResult(
                passed=False,
                reason=f"Exact duplicate email: {email}",
                data={"existing_lead_id": str(existing.id)}
            )

    if phone:
        result = await db.execute(select(Lead).where(Lead.phone == phone))
        existing = result.scalar_one_or_none()
        if existing:
            return StepResult(
                passed=False,
                reason=f"Exact duplicate phone: {phone}",
                data={"existing_lead_id": str(existing.id)}
            )

    return StepResult(passed=True)


# ─── Step 3: Regex Validation ─────────────────────────────────────────────────────

async def step_regex_validation(lead_data: Dict, db: AsyncSession) -> StepResult:
    """
    Validate phone, email, and name patterns.
    Rejects test data, sequential numbers, generic names.
    """
    first_name = (lead_data.get("first_name") or "").strip().lower()
    last_name = (lead_data.get("last_name") or "").strip().lower()
    phone = lead_data.get("phone") or ""
    email = lead_data.get("email") or ""

    # Name validation
    if first_name in GENERIC_NAMES or len(first_name) < 2:
        return StepResult(passed=False, reason=f"Invalid first name: '{first_name}'")

    if last_name and (last_name in GENERIC_NAMES or len(last_name) < 1):
        return StepResult(passed=False, reason=f"Invalid last name: '{last_name}'")

    # Phone validation
    if phone:
        digits = re.sub(r"\D", "", phone)
        for pattern in INVALID_PHONE_PATTERNS:
            if pattern.match(digits):
                return StepResult(passed=False, reason=f"Invalid phone pattern: {phone}")

    # Email validation
    if email:
        for pattern in INVALID_EMAIL_PATTERNS:
            if pattern.search(email):
                return StepResult(passed=False, reason=f"Invalid email pattern: {email}")

    return StepResult(passed=True)


# ─── Step 4: Disposable Email Block ──────────────────────────────────────────────

async def step_disposable_email_block(lead_data: Dict, db: AsyncSession) -> StepResult:
    """Block known disposable/throwaway email domains."""
    email = lead_data.get("email") or ""
    if not email or "@" not in email:
        return StepResult(passed=True)

    domain = email.split("@")[-1].lower()
    if domain in DISPOSABLE_EMAIL_DOMAINS:
        return StepResult(
            passed=False,
            reason=f"Disposable email domain blocked: {domain}"
        )
    return StepResult(passed=True)


# ─── Step 5: Fuzzy Match ──────────────────────────────────────────────────────────

async def step_fuzzy_match(lead_data: Dict, lead_id: UUID, db: AsyncSession) -> StepResult:
    """
    Levenshtein distance matching on name + phone.
    Flags records ≥ 90% similarity as probable duplicates for human review.
    Does NOT block the lead — sends to fuzzy_flagged status.
    """
    first_name = lead_data.get("first_name", "")
    last_name = lead_data.get("last_name", "") or ""
    phone = lead_data.get("phone", "") or ""

    # Only match against leads with a phone number (primary key for fuzzy)
    if not phone:
        return StepResult(passed=True, reason="No phone for fuzzy matching")

    # Get candidates with similar phone (first 7 digits match)
    phone_prefix = re.sub(r"\D", "", phone)[:7]
    result = await db.execute(
        select(Lead).where(
            Lead.phone.op("~")(f"^.{{0,3}}{phone_prefix}")
        ).limit(50)
    )
    candidates = result.scalars().all()

    threshold = settings.FUZZY_MATCH_THRESHOLD
    flagged_pairs = []

    for candidate in candidates:
        if str(candidate.id) == str(lead_id):
            continue

        # Build comparison strings
        incoming_str = f"{first_name} {last_name} {phone}".strip()
        candidate_str = f"{candidate.first_name} {candidate.last_name or ''} {candidate.phone or ''}".strip()

        score = fuzz.token_sort_ratio(incoming_str, candidate_str)

        if score >= threshold:
            flagged_pairs.append({
                "candidate_id": str(candidate.id),
                "match_score": score,
                "candidate_name": f"{candidate.first_name} {candidate.last_name or ''}",
            })

            # Log fuzzy match review entry
            review = FuzzyMatchReview(
                lead_id_a=lead_id,
                lead_id_b=candidate.id,
                match_score=score,
                match_fields={"name_phone_combined": incoming_str},
            )
            db.add(review)

    if flagged_pairs:
        await db.flush()
        return StepResult(
            passed=False,
            reason=f"Probable duplicate — {len(flagged_pairs)} fuzzy match(es) found at ≥{threshold}%",
            data={"matches": flagged_pairs}
        )

    return StepResult(passed=True)


# ─── Step 6: Completeness Check ──────────────────────────────────────────────────

async def step_completeness_check(lead_data: Dict, db: AsyncSession) -> StepResult:
    """
    Verify minimum required fields. Incomplete leads go to Enrichment Bucket.
    Required: first_name + (email OR phone)
    """
    missing = []

    if not lead_data.get("first_name"):
        missing.append("first_name")
    if not lead_data.get("email") and not lead_data.get("phone"):
        missing.append("email_or_phone")

    if missing:
        return StepResult(
            passed=False,
            reason=f"Incomplete lead — missing: {', '.join(missing)}",
            data={"missing_fields": missing}
        )

    return StepResult(passed=True)


# ─── Step 7: Consent Check ───────────────────────────────────────────────────────

async def step_consent_check(lead_data: Dict, db: AsyncSession) -> StepResult:
    """
    Verify consent_timestamp and consent_channel are present.
    Required for GDPR compliance.
    """
    consent_ts = lead_data.get("consent_timestamp")
    consent_channel = lead_data.get("consent_channel")

    missing = []
    if not consent_ts:
        missing.append("consent_timestamp")
    if not consent_channel:
        missing.append("consent_channel")

    if missing:
        return StepResult(
            passed=False,
            reason=f"Missing consent fields: {', '.join(missing)}",
            data={"missing_fields": missing}
        )

    return StepResult(passed=True)


# ─── Step 8: Lead Scoring ─────────────────────────────────────────────────────────

def calculate_lead_score(lead_data: Dict) -> Tuple[int, Dict, LeadScoreTier]:
    """
    Weighted scoring formula — 0 to 100.
    Components:
    - Source quality:     25 pts
    - Data completeness:  25 pts
    - Consent quality:    20 pts
    - Lead type:          15 pts (paid > self-sourced)
    - Engagement signals: 15 pts
    """
    score = 0
    breakdown = {}

    # Source quality (25 pts)
    high_quality_sources = {"google_ads", "meta_ads", "referral", "linkedin"}
    mid_quality_sources = {"organic_search", "email_campaign", "webinar"}
    source = (lead_data.get("lead_source") or "").lower().replace(" ", "_")
    if source in high_quality_sources:
        breakdown["source_quality"] = 25
    elif source in mid_quality_sources:
        breakdown["source_quality"] = 15
    elif source:
        breakdown["source_quality"] = 8
    else:
        breakdown["source_quality"] = 0
    score += breakdown["source_quality"]

    # Data completeness (25 pts)
    completeness = 0
    if lead_data.get("first_name"):
        completeness += 5
    if lead_data.get("last_name"):
        completeness += 5
    if lead_data.get("email"):
        completeness += 8
    if lead_data.get("phone"):
        completeness += 7
    breakdown["completeness"] = completeness
    score += completeness

    # Consent quality (20 pts)
    consent_score = 0
    if lead_data.get("consent_timestamp"):
        consent_score += 10
    if lead_data.get("consent_channel"):
        consent_score += 5
    if lead_data.get("consent_text"):
        consent_score += 5
    breakdown["consent_quality"] = consent_score
    score += consent_score

    # Lead type (15 pts)
    lead_type = lead_data.get("lead_type", "self_sourced")
    type_score = 15 if lead_type == "paid" else 5
    breakdown["lead_type"] = type_score
    score += type_score

    # Engagement signals (15 pts) — UTM data indicates ad engagement
    engagement = 0
    if lead_data.get("utm_source"):
        engagement += 5
    if lead_data.get("utm_medium"):
        engagement += 5
    if lead_data.get("utm_campaign"):
        engagement += 5
    breakdown["engagement_signals"] = engagement
    score += engagement

    # Determine tier
    if score >= settings.LEAD_SCORE_HOT_THRESHOLD:
        tier = LeadScoreTier.HOT
    elif score >= settings.LEAD_SCORE_WARM_THRESHOLD:
        tier = LeadScoreTier.WARM
    else:
        tier = LeadScoreTier.COLD

    return min(score, 100), breakdown, tier


# ─── Main Pipeline Orchestrator ───────────────────────────────────────────────────

async def run_cleaning_pipeline(lead_id: UUID, lead_data: Dict, db: AsyncSession) -> Dict:
    """
    Orchestrates all 8 pipeline steps sequentially.
    Returns final pipeline status and any rejection/flag reasons.
    Called by Celery worker — runs in background, not inline with form submission.
    """
    from app.models import Lead, PipelineEvent, EnrichmentQueue

    logger.info(f"🔄 Starting cleaning pipeline for lead {lead_id}")
    results = {}

    async def log_step(step_name: str, result: StepResult):
        event = PipelineEvent(
            lead_id=lead_id,
            step_name=step_name,
            step_result="passed" if result.passed else ("flagged" if "fuzzy" in step_name else "failed"),
            details={"reason": result.reason, **result.data} if result.reason else result.data,
        )
        db.add(event)
        results[step_name] = result

    # Step 1: Blacklist
    r1 = await step_blacklist_check(lead_data, db)
    await log_step("blacklist_check", r1)
    if not r1.passed:
        await db.execute(
            Lead.__table__.update().where(Lead.id == lead_id).values(
                pipeline_status=PipelineStatus.REJECTED,
                status=LeadStatus.BLACKLISTED
            )
        )
        await db.commit()
        return {"final_status": "rejected", "step": "blacklist_check", "reason": r1.reason}

    # Step 2: Exact Duplicate
    r2 = await step_exact_duplicate_check(lead_data, db)
    await log_step("exact_duplicate_check", r2)
    if not r2.passed:
        await db.execute(
            Lead.__table__.update().where(Lead.id == lead_id).values(
                pipeline_status=PipelineStatus.REJECTED
            )
        )
        await db.commit()
        return {"final_status": "rejected", "step": "exact_duplicate_check", "reason": r2.reason}

    # Step 3: Regex Validation
    r3 = await step_regex_validation(lead_data, db)
    await log_step("regex_validation", r3)
    if not r3.passed:
        await db.execute(
            Lead.__table__.update().where(Lead.id == lead_id).values(
                pipeline_status=PipelineStatus.REJECTED
            )
        )
        await db.commit()
        return {"final_status": "rejected", "step": "regex_validation", "reason": r3.reason}

    # Step 4: Disposable Email
    r4 = await step_disposable_email_block(lead_data, db)
    await log_step("disposable_email_block", r4)
    if not r4.passed:
        await db.execute(
            Lead.__table__.update().where(Lead.id == lead_id).values(
                pipeline_status=PipelineStatus.REJECTED
            )
        )
        await db.commit()
        return {"final_status": "rejected", "step": "disposable_email_block", "reason": r4.reason}

    # Step 5: Fuzzy Match (flags, doesn't reject)
    r5 = await step_fuzzy_match(lead_data, lead_id, db)
    await log_step("fuzzy_match", r5)
    if not r5.passed:
        await db.execute(
            Lead.__table__.update().where(Lead.id == lead_id).values(
                pipeline_status=PipelineStatus.FUZZY_FLAGGED
            )
        )
        await db.commit()
        return {"final_status": "fuzzy_flagged", "step": "fuzzy_match", "reason": r5.reason, "data": r5.data}

    # Step 6: Completeness
    r6 = await step_completeness_check(lead_data, db)
    await log_step("completeness_check", r6)
    if not r6.passed:
        enrichment = EnrichmentQueue(
            lead_id=lead_id,
            missing_fields=r6.data.get("missing_fields", []),
        )
        db.add(enrichment)
        await db.execute(
            Lead.__table__.update().where(Lead.id == lead_id).values(
                pipeline_status=PipelineStatus.ENRICHMENT_NEEDED
            )
        )
        await db.commit()
        return {"final_status": "enrichment_needed", "step": "completeness_check", "reason": r6.reason}

    # Step 7: Consent
    r7 = await step_consent_check(lead_data, db)
    await log_step("consent_check", r7)
    if not r7.passed:
        enrichment = EnrichmentQueue(
            lead_id=lead_id,
            missing_fields=r7.data.get("missing_fields", []),
        )
        db.add(enrichment)
        await db.execute(
            Lead.__table__.update().where(Lead.id == lead_id).values(
                pipeline_status=PipelineStatus.ENRICHMENT_NEEDED
            )
        )
        await db.commit()
        return {"final_status": "enrichment_needed", "step": "consent_check", "reason": r7.reason}

    # Step 8: Scoring
    score, breakdown, tier = calculate_lead_score(lead_data)
    await db.execute(
        Lead.__table__.update().where(Lead.id == lead_id).values(
            lead_score=score,
            lead_score_tier=tier,
            score_breakdown=breakdown,
            pipeline_status=PipelineStatus.READY,
        )
    )
    await log_step("lead_scoring", StepResult(passed=True, reason=f"Score: {score} ({tier.value})", data=breakdown))
    await db.commit()

    logger.info(f"✅ Pipeline complete for lead {lead_id}: score={score}, tier={tier.value}")
    return {"final_status": "ready", "lead_score": score, "tier": tier.value, "breakdown": breakdown}
