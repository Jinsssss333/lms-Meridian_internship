"""
Performance-Weighted Round-Robin Assignment Engine (Refactored)

Formula:
    Adjusted Team Weight = (Team Size / Total Active Agents) * P_team
    P_team = Team Conversion Rate % / Average Company Conversion Rate %

Rules enforced:
- Hot leads (score >= 85) route to senior agents first (TL / Sales Head)
- is_eligible_for_routing flag allows TLs to receive leads like executives
- Max Active Leads cap skips overloaded agents regardless of weight
- HR constraints: account cannot go Inactive if active leads > 0
"""

import asyncio
import uuid
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from loguru import logger
from sqlalchemy import select, update, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import AsyncSessionLocal
from app.models import (
    Lead, User, Team, AssignmentEvent, LeadActivityLog,
    LeadStatus, PipelineStatus, ActivityType, LeadScoreTier, UserRole
)


# ─── Weight Recalculation ─────────────────────────────────────────────────────

async def recalculate_team_weights(db: AsyncSession) -> None:
    """
    Recalculates Performance-Weighted share for every active agent.

    Adjusted Team Weight = (Team Size / Total Active Agents) * P_team
    P_team = team.team_conversion_rate / avg_company_conversion_rate
    """
    # Total active routable agents across all teams
    total_result = await db.execute(
        select(func.count(User.id)).where(
            User.is_active == True,
            User.is_eligible_for_routing == True,
        )
    )
    total_active = total_result.scalar() or 1

    # Average company conversion rate
    avg_result = await db.execute(
        select(func.avg(Team.team_conversion_rate)).where(Team.is_active == True)
    )
    avg_conv_rate = avg_result.scalar() or 1.0
    if avg_conv_rate == 0:
        avg_conv_rate = 1.0

    # Per-team agents
    teams_result = await db.execute(
        select(Team).where(Team.is_active == True)
    )
    teams = teams_result.scalars().all()

    for team in teams:
        # Count active routable members in this team
        team_size_result = await db.execute(
            select(func.count(User.id)).where(
                User.team_id == team.id,
                User.is_active == True,
                User.is_eligible_for_routing == True,
            )
        )
        team_size = team_size_result.scalar() or 0
        if team_size == 0:
            continue

        # P_team = team conversion rate / avg company conversion rate
        team_conv = team.team_conversion_rate or 1.0
        p_team = team_conv / avg_conv_rate

        # Adjusted weight for each agent in this team
        base_weight = team_size / total_active
        adjusted_weight = base_weight * p_team

        # Apply to all routable agents in the team
        await db.execute(
            update(User)
            .where(
                User.team_id == team.id,
                User.is_active == True,
                User.is_eligible_for_routing == True,
            )
            .values(weighted_share=round(adjusted_weight, 6))
        )

    await db.commit()
    logger.info("✅ Team weights recalculated (Performance-Weighted RR)")


# ─── Eligible Agent Selection ─────────────────────────────────────────────────

async def get_eligible_agents(
    score_tier: Optional[LeadScoreTier],
    team_id: Optional[UUID],
    db: AsyncSession,
) -> list[User]:
    """
    Returns agents eligible for assignment, sorted by:
    1. weighted_share DESC (higher performance-weighted teams first)
    2. current_active_leads ASC (least loaded agent within same weight)

    HOT leads (score >= 85): prefer Sales Head / TL first; fallback to Executives.
    is_eligible_for_routing must be True for TLs to receive leads.
    """
    base_query = (
        select(User)
        .where(
            User.is_active == True,
            User.is_eligible_for_routing == True,
        )
        .order_by(User.weighted_share.desc(), User.current_active_leads.asc())
    )

    if team_id:
        base_query = base_query.where(User.team_id == team_id)

    result = await db.execute(base_query)
    all_eligible = result.scalars().all()

    # Hot leads: prefer senior roles first
    if score_tier == LeadScoreTier.HOT:
        senior = [
            u for u in all_eligible
            if u.role in (UserRole.SALES_HEAD, UserRole.TL)
        ]
        if senior:
            return senior
        # Fallback to all eligible if no senior agents available
        logger.warning("No senior agents for HOT lead — falling back to all eligible agents")

    return all_eligible


# ─── Dynamic Capacity Check ───────────────────────────────────────────────────

async def get_agent_active_lead_count(agent_id: UUID, db: AsyncSession) -> int:
    """
    Dynamic Lead Capacity Query.
    Counts active leads assigned to the agent that are NOT in terminal stages.
    """
    terminal_stages = ["Closed Won", "Closed Lost", "Archived"]
    
    result = await db.execute(
        select(func.count(Lead.id)).where(
            Lead.assigned_agent_id == agent_id,
            Lead.status == LeadStatus.ACTIVE,
            Lead.pipeline_stage.notin_(terminal_stages)
        )
    )
    return result.scalar() or 0


# ─── Main Assignment ──────────────────────────────────────────────────────────

async def assign_lead_weighted_rr(
    lead_id: UUID,
    db: AsyncSession,
) -> Optional[User]:
    """
    Main assignment function — Performance-Weighted Round-Robin.

    Steps:
    1. Fetch lead + verify it's READY for assignment
    2. Recalculate weights (in case agent availability changed)
    3. Get eligible agents (score-tier filtered)
    4. Pick top agent
    5. Update lead ownership fields
    6. Increment agent's current_active_leads
    7. Log AssignmentEvent (append-only)
    8. Log LeadActivityLog (append-only)
    9. Fire webhook (non-blocking)
    10. Commit
    """
    # 1. Fetch lead
    result = await db.execute(select(Lead).where(Lead.id == lead_id))
    lead = result.scalar_one_or_none()
    if not lead:
        logger.error(f"Assignment failed: lead {lead_id} not found")
        return None

    if lead.pipeline_status != PipelineStatus.READY:
        logger.warning(f"Lead {lead_id} not READY (status: {lead.pipeline_status})")
        return None

    # 2. Recalculate weights
    await recalculate_team_weights(db)

    # 3. Get eligible agents
    agents = await get_eligible_agents(
        score_tier=lead.lead_score_tier,
        team_id=None,  # global pool — can restrict to a team_id if needed
        db=db,
    )

    if not agents:
        logger.warning(f"No eligible agents for lead {lead_id} — left in READY queue")
        return None

    # 4. Pick top agent by verifying dynamic capacity
    chosen = None
    for agent in agents:
        current_load = await get_agent_active_lead_count(agent.id, db)
        
        if current_load >= agent.max_active_leads_cap:
            logger.info(
                f"⏭️  Skipping agent {agent.email} (Load: {current_load}/{agent.max_active_leads_cap}) — Cap Reached."
            )
            continue
            
        chosen = agent
        break
        
    if not chosen:
        logger.warning(f"All eligible agents are at capacity. Lead {lead_id} left in READY queue.")
        return None

    # 5. Update lead
    now = datetime.now(timezone.utc)
    await db.execute(
        update(Lead)
        .where(Lead.id == lead_id)
        .values(
            assigned_agent_id=chosen.id,
            primary_owner_id=chosen.id,
            assigned_tl_id=chosen.team.tl_id if chosen.team else None,
            pipeline_status=PipelineStatus.ASSIGNED,
            age_clock=now,
        )
    )

    # 6. Increment agent load statically (as a fast cache, though dynamic load handles the truth)
    await db.execute(
        update(User)
        .where(User.id == chosen.id)
        .values(current_active_leads=User.current_active_leads + 1)
    )

    # 7. Log AssignmentEvent
    event = AssignmentEvent(
        lead_id=lead_id,
        assigned_to_id=chosen.id,
        assigned_by="system_wrr",
        score_tier=lead.lead_score_tier,
        routing_reason=(
            f"Performance-Weighted RR: team_weight={chosen.weighted_share:.4f}, "
            f"active_leads={chosen.current_active_leads}"
        ),
    )
    db.add(event)

    # 8. Log activity
    activity = LeadActivityLog(
        lead_id=lead_id,
        activity_type=ActivityType.ASSIGNED,
        performed_by_id=None,
        description=f"Auto-assigned to {chosen.first_name} {chosen.last_name} via Performance-Weighted RR",
        is_meaningful_contact=False,
    )
    db.add(activity)

    await db.commit()

    # 9. Fire webhook (non-blocking)
    try:
        from app.webhooks.engine import fire_webhook
        asyncio.create_task(
            fire_webhook(
                event_type="lead.assigned",
                lead_id=lead_id,
                payload={
                    "lead_id": str(lead_id),
                    "assigned_to": str(chosen.id),
                    "agent_name": f"{chosen.first_name} {chosen.last_name}",
                    "score_tier": lead.lead_score_tier.value if lead.lead_score_tier else None,
                    "assigned_at": now.isoformat(),
                },
                db=db,
            )
        )
    except Exception as e:
        logger.warning(f"Webhook fire failed (non-critical): {e}")

    logger.info(
        f"✅ Lead {lead_id} assigned to {chosen.first_name} {chosen.last_name} "
        f"[weight={chosen.weighted_share:.4f}]"
    )
    return chosen


# ─── Release Lead ─────────────────────────────────────────────────────────────

async def release_lead_from_agent(lead_id: UUID, db: AsyncSession) -> None:
    """Decrement agent's current_active_leads when lead is closed or reassigned."""
    result = await db.execute(
        select(Lead.assigned_agent_id).where(Lead.id == lead_id)
    )
    agent_id = result.scalar_one_or_none()
    if not agent_id:
        return

    await db.execute(
        update(User)
        .where(User.id == agent_id, User.current_active_leads > 0)
        .values(current_active_leads=User.current_active_leads - 1)
    )
    await db.commit()
    logger.info(f"Released lead {lead_id} from agent {agent_id}")


# ─── Bulk TL Transfer ─────────────────────────────────────────────────────────

async def bulk_reassign_tl_transfer(
    old_tl_id: UUID,
    new_tl_id: UUID,
    db: AsyncSession,
) -> int:
    """
    HR Transfer: TL handover.
    Re-points assigned_tl_id FK for all active leads — no data movement between tables.
    Returns count of leads updated.
    """
    result = await db.execute(
        update(Lead)
        .where(
            Lead.assigned_tl_id == old_tl_id,
            Lead.status == LeadStatus.ACTIVE,
        )
        .values(assigned_tl_id=new_tl_id)
        .returning(Lead.id)
    )
    updated_ids = result.fetchall()
    count = len(updated_ids)

    # Log bulk reassignment activity on each lead
    for (lid,) in updated_ids:
        db.add(LeadActivityLog(
            lead_id=lid,
            activity_type=ActivityType.REASSIGNED,
            description=f"TL transfer: {old_tl_id} → {new_tl_id}",
            is_meaningful_contact=False,
        ))

    await db.commit()
    logger.info(f"TL transfer complete: {count} leads moved from TL {old_tl_id} → {new_tl_id}")
    return count


# ─── HR: Promotion ────────────────────────────────────────────────────────────

async def promote_agent(
    agent_id: UUID,
    new_role: UserRole,
    db: AsyncSession,
) -> User:
    """
    Elevates agent role (e.g., Sales Executive → TL) without changing their UUID.
    RBAC permissions update dynamically — no record recreation.
    """
    result = await db.execute(select(User).where(User.id == agent_id))
    agent = result.scalar_one_or_none()
    if not agent:
        raise ValueError(f"Agent {agent_id} not found")

    old_role = agent.role
    await db.execute(
        update(User).where(User.id == agent_id).values(role=new_role)
    )
    await db.commit()
    await db.refresh(agent)

    logger.info(f"Promoted agent {agent_id}: {old_role} → {new_role}")
    return agent


# ─── HR: Termination Guard ────────────────────────────────────────────────────

async def deactivate_agent(
    agent_id: UUID,
    reassign_to_id: UUID,
    db: AsyncSession,
) -> int:
    """
    Hard-enforced system constraint:
    Agent CANNOT be set Inactive/Terminated if current_active_leads > 0.

    Must bulk-reassign all leads first, then deactivate.
    Returns count of leads reassigned.
    """
    result = await db.execute(select(User).where(User.id == agent_id))
    agent = result.scalar_one_or_none()
    if not agent:
        raise ValueError(f"Agent {agent_id} not found")

    if agent.current_active_leads > 0:
        raise ValueError(
            f"Cannot deactivate agent {agent_id}: they have {agent.current_active_leads} "
            f"active leads. Reassign all leads first using bulk_reassign_agent()."
        )

    await db.execute(
        update(User).where(User.id == agent_id).values(is_active=False)
    )
    await db.commit()
    logger.info(f"Agent {agent_id} deactivated")
    return 0


async def bulk_reassign_agent(
    from_agent_id: UUID,
    to_agent_id: UUID,
    db: AsyncSession,
) -> int:
    """
    Bulk-reassign all active leads from one agent to another.
    Required before deactivate_agent() can succeed.
    """
    result = await db.execute(
        update(Lead)
        .where(
            Lead.assigned_agent_id == from_agent_id,
            Lead.status == LeadStatus.ACTIVE,
        )
        .values(
            assigned_agent_id=to_agent_id,
            primary_owner_id=to_agent_id,
        )
        .returning(Lead.id)
    )
    lead_ids = result.fetchall()
    count = len(lead_ids)

    # Update agent load counters
    await db.execute(
        update(User)
        .where(User.id == from_agent_id)
        .values(current_active_leads=0)
    )
    await db.execute(
        update(User)
        .where(User.id == to_agent_id)
        .values(current_active_leads=User.current_active_leads + count)
    )

    for (lid,) in lead_ids:
        db.add(LeadActivityLog(
            lead_id=lid,
            activity_type=ActivityType.REASSIGNED,
            description=f"Bulk reassignment: agent {from_agent_id} → {to_agent_id} (pre-termination)",
            is_meaningful_contact=False,
        ))

    await db.commit()
    logger.info(f"Bulk reassigned {count} leads: {from_agent_id} → {to_agent_id}")
    return count
