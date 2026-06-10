"""
Reports Router — /api/v1/reports/

Analytics and reporting endpoints updated to use Contact model.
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
from app.models import Contact, LeadSourceMaster, FollowUp, User, UserRole
from app.schemas import (
    AgingReport,
    DashboardStats,
    FunnelData,
    SLABreachReport,
    SourcePerformance,
    StageMetrics,
)

router = APIRouter()

def _build_role_filter(current_user: User) -> list:
    """Build SQLAlchemy WHERE clause list based on user role."""
    from sqlalchemy import or_
    filters = [Contact.is_deleted == False]
    if current_user.role in (UserRole.ADMIN, UserRole.MANAGER, UserRole.SALES_HEAD):
        pass # No extra filter
    else:
        filters.append(Contact.allocated_to_id == current_user.id)
    return filters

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
    now = datetime.now(timezone.utc)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    base_filter = _build_role_filter(current_user)

    total_result = await db.execute(select(func.count(Contact.id)).where(*base_filter))
    total_leads = total_result.scalar_one()

    new_today_result = await db.execute(
        select(func.count(Contact.id)).where(*base_filter, Contact.created_at >= today_start)
    )
    new_today = new_today_result.scalar_one()

    active_result = await db.execute(
        select(func.count(Contact.id)).where(*base_filter, Contact.lead_status.in_(["Open", "In Progress", "Callback Requested"]))
    )
    active_leads = active_result.scalar_one()

    # Priorities (Case-insensitive)
    hot_result = await db.execute(
        select(func.count(Contact.id)).where(*base_filter, func.lower(Contact.lead_priority) == "high")
    )
    hot_leads = hot_result.scalar_one()

    warm_result = await db.execute(
        select(func.count(Contact.id)).where(*base_filter, func.lower(Contact.lead_priority) == "medium")
    )
    warm_leads = warm_result.scalar_one()

    cold_result = await db.execute(
        select(func.count(Contact.id)).where(*base_filter, func.lower(Contact.lead_priority) == "low")
    )
    cold_leads = cold_result.scalar_one()

    archived_result = await db.execute(
        select(func.count(Contact.id)).where(*base_filter, func.lower(Contact.lead_status) == "closed")
    )
    archived_count = archived_result.scalar_one()
    conversion_rate = round((archived_count / total_leads * 100), 2) if total_leads > 0 else 0.0

    return DashboardStats(
        total_leads=total_leads,
        new_today=new_today,
        active_leads=active_leads,
        sla_breached_count=0,
        age_breached_count=0,
        hot_leads=hot_leads,
        warm_leads=warm_leads,
        cold_leads=cold_leads,
        conversion_rate=conversion_rate,
        avg_lead_score=0.0,
    )

@router.get(
    "/source-performance",
    response_model=list[SourcePerformance],
    summary="Lead source performance breakdown",
    status_code=status.HTTP_200_OK,
)
async def get_source_performance(
    days: int = Query(default=30, ge=1, le=365),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_sales_head_plus),
) -> list[SourcePerformance]:
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    
    # Needs outer join because lead_source_id could be null
    source_stats_result = await db.execute(
        select(
            LeadSourceMaster.source_name,
            func.count(Contact.id).label("total"),
            func.sum(case((func.lower(Contact.lead_status) == "closed", 1), else_=0)).label("converted")
        )
        .join(LeadSourceMaster, Contact.lead_source_id == LeadSourceMaster.id, isouter=True)
        .where(Contact.created_at >= cutoff, Contact.is_deleted == False)
        .group_by(LeadSourceMaster.source_name)
        .order_by(func.count(Contact.id).desc())
    )
    rows = source_stats_result.all()

    results = []
    for row in rows:
        total = row.total or 0
        converted = row.converted or 0
        results.append(
            SourcePerformance(
                source=row.source_name or "Unknown Source",
                total_leads=total,
                contacted_pct=0.0,
                converted_pct=round((converted / total * 100), 2) if total > 0 else 0.0,
                avg_lead_score=0.0,
            )
        )
    return results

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
    base_filter = _build_role_filter(current_user)

    stage_stats_result = await db.execute(
        select(
            Contact.lead_status.label("stage"),
            func.count(Contact.id).label("lead_count"),
        )
        .where(*base_filter, Contact.lead_status.is_not(None))
        .group_by(Contact.lead_status)
        .order_by(func.count(Contact.id).desc())
    )
    stage_rows = stage_stats_result.all()

    stages = []
    for row in stage_rows:
        stages.append(
            StageMetrics(
                stage=row.stage or "Unknown",
                lead_count=row.lead_count,
                avg_time_in_stage_hours=0.0,
                sla_breach_count=0,
            )
        )
    return FunnelData(stages=stages)

@router.get(
    "/sla-breach",
    response_model=list[SLABreachReport],
    summary="SLA breach report (Stubbed)",
    status_code=status.HTTP_200_OK,
)
async def get_sla_breach_report() -> list[SLABreachReport]:
    return []

@router.get(
    "/aging",
    response_model=list[AgingReport],
    summary="Aging report (Stubbed)",
    status_code=status.HTTP_200_OK,
)
async def get_aging_report() -> list[AgingReport]:
    return []

@router.get(
    "/agent-performance",
    response_model=list[dict],
    summary="Per-agent performance metrics",
    status_code=status.HTTP_200_OK,
)
async def get_agent_performance(
    days: int = Query(default=30, ge=1, le=365),
    team_id: Optional[UUID] = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_sales_head_plus),
) -> list[dict]:
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)

    agents_query = select(User).where(User.is_active == True)
    if team_id:
        agents_query = agents_query.where(User.team_id == team_id)

    agents_result = await db.execute(agents_query)
    agents = agents_result.scalars().all()

    performance = []
    for agent in agents:
        leads_result = await db.execute(
            select(
                func.count(Contact.id).label("total"),
                func.sum(case((Contact.lead_status.in_(["Open", "In Progress"]), 1), else_=0)).label("active"),
                func.sum(case((func.lower(Contact.lead_status) == "closed", 1), else_=0)).label("converted"),
            ).where(
                Contact.allocated_to_id == agent.id,
                Contact.created_at >= cutoff,
                Contact.is_deleted == False,
            )
        )
        lead_stats = leads_result.one()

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
            "sla_breached_leads": 0,
            "conversion_rate": round((converted / total * 100), 2) if total > 0 else 0.0,
            "avg_lead_score": 0.0,
            "activity_count": 0,
            "current_active_leads": 0,
        })

    performance.sort(key=lambda x: x["converted_leads"], reverse=True)
    return performance
