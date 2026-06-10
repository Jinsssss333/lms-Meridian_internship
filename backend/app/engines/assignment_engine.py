from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import func
from typing import Optional, List
import uuid

from app.models import User, Team, AgentKPIWeekly, AvailabilityStatusEnum, UserStatusEnum

async def get_eligible_agents(db: AsyncSession) -> List[User]:
    """Layer 1: Hard Eligibility Filter"""
    # Agents must be Active, have status Available or Wrap-Up, and not exceed max active leads.
    # For a real implementation, active leads count would be checked dynamically.
    query = (
        select(User)
        .where(User.status == UserStatusEnum.ACTIVE.value)
        .where(User.availability_status.in_([AvailabilityStatusEnum.AVAILABLE.value, AvailabilityStatusEnum.WRAP_UP.value]))
        # Assuming current_active_leads is maintained or queried. For now we fetch all eligible by status.
    )
    result = await db.execute(query)
    return result.scalars().all()


async def route_lead(db: AsyncSession, lead_id: str) -> Optional[User]:
    """
    3-Layer Assignment Engine.
    Layer 1: Eligibility
    Layer 2: Team Weight (Mocked as simple round robin for now)
    Layer 3: Agent Routing Score (Mocked using performance_score)
    """
    eligible_agents = await get_eligible_agents(db)
    if not eligible_agents:
        return None
        
    # Group by team
    teams_dict = {}
    for agent in eligible_agents:
        teams_dict.setdefault(agent.team_id, []).append(agent)
        
    # Layer 2: Select Team (simplified)
    # Ideally, we query last assigned team to round-robin
    team_ids = list(teams_dict.keys())
    if not team_ids:
        return None
    selected_team_id = team_ids[0] # Simplification
    
    # Layer 3: Weighted Round Robin by KPI Score inside team
    agents_in_team = teams_dict[selected_team_id]
    
    # Sort agents by highest routing score (using performance_score as proxy)
    agents_in_team.sort(key=lambda x: x.performance_score or 0.0, reverse=True)
    
    selected_agent = agents_in_team[0]
    
    return selected_agent
