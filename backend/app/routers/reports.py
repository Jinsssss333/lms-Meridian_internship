"""
Reports Router — /api/v1/reports/

Analytics and reporting endpoints.

Endpoints:
  GET /reports/dashboard          — Dashboard KPI summary stats
  GET /reports/source-performance — Lead source breakdown table
  GET /reports/pipeline-funnel    — Funnel data per stage
  GET /reports/sla-breach         — SLA breached leads report
  GET /reports/aging              — Aging report (inactive leads)
  GET /reports/agent-performance  — Per-agent performance metrics
"""

from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from loguru import logger
from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user, require_sales_head_plus
from app.database import get_db
from app.models import Lead, LeadActivityLog, LeadScoreTier, LeadStatus, User, UserRole
from app.schemas import (
    AgingReport,
    DashboardStats,
    FunnelData,
    SLABreachReport,
    SourcePerformance,
    StageMetrics,
)

router = APIRouter()


# ─── GET /reports/dashboard ───────────────────────────────────────────────────────


@router.get(
    "/dashboard",
    response_model=DashboardStats,
    summary="Dashboard KPI statistics",
    status_code=status.HTTP_200_OK,
)
async def get_dashboard_stats(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DashboardStats:
    """
    Returns high-level KPI stats for the dashboard.

    Role scoping:
    - Admin/Manager: system-wide stats
    - TL: team-level stats (their assigned leads)
    - Agent: own leads only

    Stats include: total leads, new today, active, SLA breach count,
    age breach count, hot/warm/cold tier breakdown, conversion rate,
    average lead score.
    """
    now = datetime.now(timezone.utc)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)

    # Base filter for role scoping
    base_filter = _build_role_filter(current_user)

    # Total leads
    total_result = await db.execute(
        select(func.count(Lead.id)).where(*base_filter)
    )
    total_leads = total_result.scalar_one()

    # New today
    new_today_result = await db.execute(
        select(func.count(Lead.id)).where(*base_filter, Lead.created_at >= today_start)
    )
    new_today = new_today_result.scalar_one()

    # Active leads
    active_result = await db.execute(
        select(func.count(Lead.id)).where(*base_filter, Lead.status == LeadStatus.ACTIVE)
    )
    active_leads = active_result.scalar_one()

    # SLA breached
    sla_result = await db.execute(
        select(func.count(Lead.id)).where(*base_filter, Lead.sla_breached == True)
    )
    sla_breached_count = sla_result.scalar_one()

    # Age breached
    age_result = await db.execute(
        select(func.count(Lead.id)).where(*base_filter, Lead.age_breached == True)
    )
    age_breached_count = age_result.scalar_one()

    # Score tiers
    hot_result = await db.execute(
        select(func.count(Lead.id)).where(
            *base_filter, Lead.lead_score_tier == LeadScoreTier.HOT
        )
    )
    hot_leads = hot_result.scalar_one()

    warm_result = await db.execute(
        select(func.count(Lead.id)).where(
            *base_filter, Lead.lead_score_tier == LeadScoreTier.WARM
        )
    )
    warm_leads = warm_result.scalar_one()

    cold_result = await db.execute(
        select(func.count(Lead.id)).where(
            *base_filter, Lead.lead_score_tier == LeadScoreTier.COLD
        )
    )
    cold_leads = cold_result.scalar_one()

    # Conversion rate (Archived = Converted/Won)
    archived_result = await db.execute(
        select(func.count(Lead.id)).where(
            *base_filter, Lead.status == LeadStatus.ARCHIVED
        )
    )
    archived_count = archived_result.scalar_one()
    conversion_rate = round((archived_count / total_leads * 100), 2) if total_leads > 0 else 0.0

    # Average lead score
    avg_score_result = await db.execute(
        select(func.avg(Lead.lead_score)).where(*base_filter)
    )
    avg_lead_score = round(avg_score_result.scalar_one() or 0.0, 2)

    logger.debug(
        f"📊 Dashboard stats fetched for {current_user.email} [{current_user.role.value}]"
    )

    return DashboardStats(
        total_leads=total_leads,
        new_today=new_today,
        active_leads=active_leads,
        sla_breached_count=sla_breached_count,
        age_breached_count=age_breached_count,
        hot_leads=hot_leads,
        warm_leads=warm_leads,
        cold_leads=cold_leads,
        conversion_rate=conversion_rate,
        avg_lead_score=avg_lead_score,
    )


# ─── GET /reports/source-performance ─────────────────────────────────────────────


@router.get(
    "/source-performance",
    response_model=list[SourcePerformance],
    summary="Lead source performance breakdown",
    status_code=status.HTTP_200_OK,
)
async def get_source_performance(
    days: int = Query(default=30, ge=1, le=365, description="Lookback period in days"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_sales_head_plus),
) -> list[SourcePerformance]:
    """
    Per-source performance table showing total leads, contact rate,
    conversion rate, and average lead score.

    'Contacted' = at least one activity log entry exists.
    'Converted' = lead status is Archived (won/closed).
    Manager+ only.
    """
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)

    # Leads grouped by source
    source_stats_result = await db.execute(
        select(
            Lead.lead_source,
            func.count(Lead.id).label("total"),
            func.avg(Lead.lead_score).label("avg_score"),
            func.sum(
                case((Lead.status == LeadStatus.ARCHIVED, 1), else_=0)
            ).label("converted"),
        )
        .where(Lead.created_at >= cutoff, Lead.lead_source.is_not(None))
        .group_by(Lead.lead_source)
        .order_by(func.count(Lead.id).desc())
    )
    rows = source_stats_result.all()

    # Get contacted lead IDs (at least one activity log entry)
    contacted_result = await db.execute(
        select(Lead.lead_source, func.count(func.distinct(LeadActivityLog.lead_id)).label("contacted"))
        .join(LeadActivityLog, Lead.id == LeadActivityLog.lead_id)
        .where(Lead.created_at >= cutoff, Lead.lead_source.is_not(None))
        .group_by(Lead.lead_source)
    )
    contacted_map = {row.lead_source: row.contacted for row in contacted_result.all()}

    results = []
    for row in rows:
        total = row.total or 0
        contacted = contacted_map.get(row.lead_source, 0)
        converted = row.converted or 0
        results.append(
            SourcePerformance(
                source=row.lead_source or "Unknown",
                total_leads=total,
                contacted_pct=round((contacted / total * 100), 2) if total > 0 else 0.0,
                converted_pct=round((converted / total * 100), 2) if total > 0 else 0.0,
                avg_lead_score=round(row.avg_score or 0.0, 2),
            )
        )

    return results


# ─── GET /reports/pipeline-funnel ─────────────────────────────────────────────────


@router.get(
    "/pipeline-funnel",
    response_model=FunnelData,
    summary="Pipeline funnel metrics per stage",
    status_code=status.HTTP_200_OK,
)
async def get_pipeline_funnel(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> FunnelData:
    """
    Returns funnel data — count of leads per stage, average time in stage
    (approximated from created_at to now for active leads), and SLA breach
    count per stage.
    """
    base_filter = _build_role_filter(current_user)

    # Leads per stage with breach count
    stage_stats_result = await db.execute(
        select(
            Lead.stage,
            func.count(Lead.id).label("lead_count"),
            func.sum(case((Lead.sla_breached == True, 1), else_=0)).label("sla_breach_count"),
        )
        .where(*base_filter, Lead.stage.is_not(None))
        .group_by(Lead.stage)
        .order_by(func.count(Lead.id).desc())
    )
    stage_rows = stage_stats_result.all()

    stages = []
    for row in stage_rows:
        # Approximate avg time in stage: avg age from created_at for active leads in this stage
        # In production this would use a stage_entered_at timestamp per lead
        avg_time_result = await db.execute(
            select(
                func.avg(
                    func.extract(
                        "epoch",
                        func.now() - Lead.created_at
                    ) / 3600  # Convert seconds → hours
                )
            ).where(*base_filter, Lead.stage == row.stage, Lead.status == LeadStatus.ACTIVE)
        )
        avg_hours = avg_time_result.scalar_one() or 0.0

        stages.append(
            StageMetrics(
                stage=row.stage or "Unknown",
                lead_count=row.lead_count,
                avg_time_in_stage_hours=round(float(avg_hours), 2),
                sla_breach_count=row.sla_breach_count or 0,
            )
        )

    return FunnelData(stages=stages)


# ─── GET /reports/sla-breach ──────────────────────────────────────────────────────


@router.get(
    "/sla-breach",
    response_model=list[SLABreachReport],
    summary="SLA breach report — leads that have breached their SLA deadline",
    status_code=status.HTTP_200_OK,
)
async def get_sla_breach_report(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[SLABreachReport]:
    """
    Lists all leads that have breached their SLA deadline,
    including hours overdue and assigned agent.

    Role scoped (same rules as list_leads).
    """
    now = datetime.now(timezone.utc)
    base_filter = _build_role_filter(current_user)

    offset = (page - 1) * page_size
    result = await db.execute(
        select(Lead)
        .where(*base_filter, Lead.sla_breached == True)
        .order_by(Lead.sla_breached_at.asc())
        .offset(offset)
        .limit(page_size)
    )
    leads = result.scalars().all()

    # Batch-fetch agent names
    agent_ids = [l.assigned_agent_id for l in leads if l.assigned_agent_id]
    agent_map: dict[UUID, str] = {}
    if agent_ids:
        agents_result = await db.execute(select(User).where(User.id.in_(agent_ids)))
        for agent in agents_result.scalars().all():
            agent_map[agent.id] = f"{agent.first_name} {agent.last_name}"

    reports = []
    for lead in leads:
        # Calculate hours overdue
        if lead.sla_deadline:
            sla_dt = lead.sla_deadline
            if sla_dt.tzinfo is None:
                sla_dt = sla_dt.replace(tzinfo=timezone.utc)
            hours_overdue = max((now - sla_dt).total_seconds() / 3600, 0.0)
        else:
            hours_overdue = 0.0

        reports.append(
            SLABreachReport(
                lead_id=lead.id,
                lead_name=f"{lead.first_name} {lead.last_name or ''}".strip(),
                stage=lead.stage or "Unknown",
                agent_name=agent_map.get(lead.assigned_agent_id),
                breached_at=lead.sla_breached_at,
                hours_overdue=round(hours_overdue, 2),
            )
        )

    return reports


# ─── GET /reports/aging ───────────────────────────────────────────────────────────


@router.get(
    "/aging",
    response_model=list[AgingReport],
    summary="Aging report — leads not meaningfully contacted in X days",
    status_code=status.HTTP_200_OK,
)
async def get_aging_report(
    days_threshold: int = Query(
        default=7,
        ge=1,
        le=90,
        description="Minimum days since last meaningful contact to include in report",
    ),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[AgingReport]:
    """
    Returns leads where age_clock (last meaningful contact timestamp)
    is older than days_threshold days. These leads are at risk of
    age-based SLA breach if not contacted soon.
    """
    cutoff = datetime.now(timezone.utc) - timedelta(days=days_threshold)
    base_filter = _build_role_filter(current_user)

    offset = (page - 1) * page_size
    result = await db.execute(
        select(Lead)
        .where(
            *base_filter,
            Lead.status == LeadStatus.ACTIVE,
            Lead.age_clock <= cutoff,
            Lead.opted_out == False,
        )
        .order_by(Lead.age_clock.asc())  # Oldest first (most urgent)
        .offset(offset)
        .limit(page_size)
    )
    leads = result.scalars().all()

    # Batch-fetch agent names
    agent_ids = [l.assigned_agent_id for l in leads if l.assigned_agent_id]
    agent_map: dict[UUID, str] = {}
    if agent_ids:
        agents_result = await db.execute(select(User).where(User.id.in_(agent_ids)))
        for agent in agents_result.scalars().all():
            agent_map[agent.id] = f"{agent.first_name} {agent.last_name}"

    now = datetime.now(timezone.utc)
    reports = []
    for lead in leads:
        age_clock = lead.age_clock
        if age_clock and age_clock.tzinfo is None:
            age_clock = age_clock.replace(tzinfo=timezone.utc)
        days_since = (now - age_clock).total_seconds() / 86400 if age_clock else 0.0

        reports.append(
            AgingReport(
                lead_id=lead.id,
                lead_name=f"{lead.first_name} {lead.last_name or ''}".strip(),
                days_since_contact=round(days_since, 2),
                stage=lead.stage or "Unknown",
                agent_name=agent_map.get(lead.assigned_agent_id),
            )
        )

    return reports


# ─── GET /reports/agent-performance ──────────────────────────────────────────────


@router.get(
    "/agent-performance",
    response_model=list[dict],
    summary="Per-agent performance metrics",
    status_code=status.HTTP_200_OK,
)
async def get_agent_performance(
    days: int = Query(default=30, ge=1, le=365, description="Lookback period in days"),
    team_id: Optional[UUID] = Query(default=None, description="Filter by team"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_sales_head_plus),
) -> list[dict]:
    """
    Returns per-agent performance metrics including:
    - Total leads assigned
    - Active leads
    - Converted (Archived) leads
    - SLA breached leads
    - Average lead score
    - Activity count (calls, emails logged)

    Manager+ only. Optionally scoped to a specific team.
    """
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)

    # Get agents to report on
    agents_query = select(User).where(
        User.is_active == True,
        User.role == UserRole.AGENT,
    )
    if team_id:
        agents_query = agents_query.where(User.team_id == team_id)

    agents_result = await db.execute(agents_query)
    agents = agents_result.scalars().all()

    performance = []
    for agent in agents:
        # Leads assigned to this agent in the lookback period
        leads_result = await db.execute(
            select(
                func.count(Lead.id).label("total"),
                func.sum(case((Lead.status == LeadStatus.ACTIVE, 1), else_=0)).label("active"),
                func.sum(case((Lead.status == LeadStatus.ARCHIVED, 1), else_=0)).label("converted"),
                func.sum(case((Lead.sla_breached == True, 1), else_=0)).label("sla_breached"),
                func.avg(Lead.lead_score).label("avg_score"),
            ).where(
                Lead.assigned_agent_id == agent.id,
                Lead.created_at >= cutoff,
            )
        )
        lead_stats = leads_result.one()

        # Activity count
        activity_result = await db.execute(
            select(func.count(LeadActivityLog.id)).where(
                LeadActivityLog.performed_by_id == agent.id,
                LeadActivityLog.created_at >= cutoff,
            )
        )
        activity_count = activity_result.scalar_one()

        total = lead_stats.total or 0
        converted = lead_stats.converted or 0

        performance.append({
            "agent_id": str(agent.id),
            "agent_name": f"{agent.first_name} {agent.last_name}",
            "email": agent.email,
            "team_id": str(agent.team_id) if agent.team_id else None,
            "total_leads": total,
            "active_leads": lead_stats.active or 0,
            "converted_leads": converted,
            "sla_breached_leads": lead_stats.sla_breached or 0,
            "conversion_rate": round((converted / total * 100), 2) if total > 0 else 0.0,
            "avg_lead_score": round(lead_stats.avg_score or 0.0, 2),
            "activity_count": activity_count,
            "current_active_leads": agent.current_active_leads,
        })

    # Sort by converted leads descending (top performers first)
    performance.sort(key=lambda x: x["converted_leads"], reverse=True)

    logger.debug(
        f"📈 Agent performance report: {len(performance)} agents, {days}d lookback by {current_user.email}"
    )
    return performance


# ─── Helper: Role-based filter builder ───────────────────────────────────────────


def _build_role_filter(current_user: User) -> list:
    """
    Build SQLAlchemy WHERE clause list based on user role.
    Returns list of conditions to be unpacked with *filter in .where().
    """
    from sqlalchemy import or_

    if current_user.role in (UserRole.ADMIN, UserRole.MANAGER):
        return []  # No filter — see everything
    elif current_user.role == UserRole.TL:
        return [
            or_(
                Lead.assigned_tl_id == current_user.id,
                Lead.assigned_agent_id == current_user.id,
            )
        ]
    else:  # AGENT
        return [Lead.assigned_agent_id == current_user.id]
