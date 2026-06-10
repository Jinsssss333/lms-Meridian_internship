from datetime import datetime
from app.models import StageEnum, Lead

SLA_TARGETS = {
    StageEnum.NEW.value: 1,          # 24 hours
    StageEnum.CONTACTED.value: 5,
    StageEnum.INTERESTED.value: 7,
    StageEnum.NEGOTIATING.value: 14
}

def check_sla_breach(lead: Lead) -> bool:
    """
    Computes SLA age dynamically based on timestamps rather than a background cron tick.
    """
    if lead.current_stage not in SLA_TARGETS:
        return False
        
    if not lead.stage_entered_at:
        return False

    target_days = SLA_TARGETS[lead.current_stage]
    
    # Calculate elapsed time considering pause logic
    elapsed = datetime.now() - lead.stage_entered_at
    
    if lead.sla_paused_from:
        # Subtract pause duration
        pause_duration = datetime.now() - lead.sla_paused_from
        elapsed -= pause_duration
        
    return elapsed.days >= target_days

def pause_sla(lead: Lead, reason: str):
    if not lead.sla_paused_from:
        lead.sla_paused_from = datetime.now()
        lead.sla_paused_reason = reason

def resume_sla(lead: Lead):
    if lead.sla_paused_from:
        # Adjust stage_entered_at to account for pause duration
        pause_duration = datetime.now() - lead.sla_paused_from
        if lead.stage_entered_at:
            lead.stage_entered_at += pause_duration
        lead.sla_paused_from = None
        lead.sla_paused_reason = None
