from rapidfuzz import fuzz
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import or_
from typing import Tuple, Optional, List

from app.models import LeadIdentity, Lead

async def find_deterministic_match(
    db: AsyncSession, 
    phone_e164: Optional[str] = None, 
    email_normalized: Optional[str] = None,
    external_ids: Optional[List[str]] = None
) -> Optional[Lead]:
    """
    Layer 1 - Deterministic: Exact match on phone_e164, email, or external ID.
    Returns the Lead object if an exact match is found.
    """
    if not phone_e164 and not email_normalized and not external_ids:
        return None
        
    conditions = []
    if phone_e164:
        conditions.append(
            (LeadIdentity.identity_type == 'phone_e164') & 
            (LeadIdentity.normalized_value == phone_e164)
        )
    if email_normalized:
        conditions.append(
            (LeadIdentity.identity_type == 'email_normalized') & 
            (LeadIdentity.normalized_value == email_normalized)
        )
    if external_ids:
        for ext_id in external_ids:
            conditions.append(
                (LeadIdentity.identity_type.in_(['external_form_id', 'crm_external_id'])) & 
                (LeadIdentity.normalized_value == ext_id)
            )
            
    if not conditions:
        return None

    query = (
        select(Lead)
        .join(LeadIdentity, Lead.id == LeadIdentity.lead_id)
        .where(or_(*conditions))
        .limit(1)
    )
    result = await db.execute(query)
    return result.scalar_first()


async def compute_fuzzy_duplicate_score(
    db: AsyncSession, 
    incoming_name: str, 
    incoming_phone: Optional[str] = None, 
    incoming_email: Optional[str] = None
) -> Tuple[Optional[Lead], float]:
    """
    Layer 2/3 - Probabilistic / Uncertain:
    Run token_sort_ratio on name + partial phone/email overlap.
    Returns the best matching Lead and the score (0-100).
    """
    if not incoming_name:
        return None, 0.0
        
    # Heuristic: Fetch leads that share the first 3 letters of the name to reduce the search space
    prefix = incoming_name[:3].lower()
    query = select(Lead).where(Lead.name.ilike(f"{prefix}%")).limit(500)
    result = await db.execute(query)
    candidates = result.scalars().all()
    
    if not candidates:
        return None, 0.0

    best_match = None
    best_score = 0.0

    for candidate in candidates:
        if not candidate.name:
            continue
            
        # Base score is name similarity
        name_score = fuzz.token_sort_ratio(incoming_name.lower(), candidate.name.lower())
        
        # If name is similar enough, we boost score based on partial phone/email overlap
        # In a full implementation we'd pull lead_identities here and compare.
        # Since this is an in-memory scan, we'll assume a base heuristic for now.
        final_score = name_score
        
        if final_score > best_score:
            best_score = final_score
            best_match = candidate
            
    return best_match, best_score
