import asyncio
import uuid
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import AsyncSessionLocal
from app.models import User, UserRoleEnum, UserStatusEnum, AvailabilityStatusEnum, Team, LeadSource, LeadFor, LeadPriorityMaster, Lead, LeadIdentity, StageEnum, LeadTypeEnum
from app.auth.__init__ import get_password_hash

async def seed():
    async with AsyncSessionLocal() as db:
        print("Seeding database...")
        
        # 1. Team
        team_id = uuid.uuid4()
        team = Team(id=team_id, name="Alpha Sales")
        db.add(team)
        
        # 2. Users
        admin_id = uuid.uuid4()
        admin = User(
            id=admin_id,
            name="Super Admin",
            email="admin@test.com",
            hashed_password=get_password_hash("password123"),
            role=UserRoleEnum.ADMIN.value,
            status=UserStatusEnum.ACTIVE.value,
            availability_status=AvailabilityStatusEnum.AVAILABLE.value
        )
        db.add(admin)
        
        agent_id = uuid.uuid4()
        agent = User(
            id=agent_id,
            name="John Agent",
            email="agent@test.com",
            hashed_password=get_password_hash("password123"),
            role=UserRoleEnum.EXECUTIVE.value,
            team_id=team_id,
            status=UserStatusEnum.ACTIVE.value,
            availability_status=AvailabilityStatusEnum.AVAILABLE.value
        )
        db.add(agent)
        
        await db.flush()
        
        # 3. Master Data
        db.add(LeadSource(name="Google Ads", default_follow_up_channel="WhatsApp"))
        db.add(LeadSource(name="Website Contact Form", default_follow_up_channel="Email"))
        db.add(LeadFor(name="Web Development"))
        db.add(LeadFor(name="SEO Services"))
        db.add(LeadPriorityMaster(name="High"))
        db.add(LeadPriorityMaster(name="Medium"))
        
        # 4. Dummy Lead
        lead_id = uuid.uuid4()
        lead = Lead(
            id=lead_id,
            name="Alice Prospect",
            current_stage=StageEnum.NEW.value,
            primary_owner_id=agent_id,
            primary_team_id=team_id,
            lead_type=LeadTypeEnum.PAID.value,
            lead_score=85
        )
        db.add(lead)
        
        ident_phone = LeadIdentity(
            lead_id=lead_id,
            identity_type="phone_e164",
            raw_value="555-1234",
            normalized_value="+15551234"
        )
        db.add(ident_phone)
        
        ident_email = LeadIdentity(
            lead_id=lead_id,
            identity_type="email_normalized",
            raw_value="alice@example.com",
            normalized_value="alice@example.com"
        )
        db.add(ident_email)
        
        await db.commit()
        print("Seeding complete.")

if __name__ == "__main__":
    asyncio.run(seed())
