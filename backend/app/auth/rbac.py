from typing import Dict, Any, List
from fastapi import Request, HTTPException
from app.models import UserRoleEnum

RBAC_MATRIX = {
    UserRoleEnum.ADMIN.value: {
        "scope": "system",
        "can": ["all"],
        "cannot": [],
        "field_mask": None
    },
    UserRoleEnum.MANAGER.value: {
        "scope": "all_teams",
        "can": [
            "view_all_leads", "view_all_reports", "approve_blacklist",
            "override_grace_limits", "resolve_cross_team_dispute",
            "reassign_any_lead", "view_compliance_events", "view_merge_logs"
        ],
        "cannot": ["change_db_schema", "manage_api_keys"],
        "field_mask": None
    },
    UserRoleEnum.TEAM_LEAD.value: {
        "scope": "own_team",
        "can": [
            "view_team_leads", "reassign_within_team", "approve_grace_extension",
            "bulk_actions", "rollback_stage", "approve_merge", "view_dispute_logs",
            "release_lock_with_reason", "view_kpi_detail"
        ],
        "cannot": ["delete_records", "access_other_teams_raw", "change_system_config"],
        "field_mask": {
            "other_team_leads": ["phone", "email", "full_notes"]
        }
    },
    UserRoleEnum.EXECUTIVE.value: {
        "scope": "own_leads",
        "can": [
            "view_own_leads", "log_call", "log_note", "update_stage",
            "schedule_callback", "view_own_kpi"
        ],
        "cannot": [
            "reassign_leads", "view_others_leads_full", "delete_records",
            "override_lock", "view_merge_logs"
        ],
        "field_mask": {
            "non_owned_leads": ["phone", "email", "notes", "history"],
            "conflict_view": ["all_except_owner_team_and_recency"]
        }
    }
}

def mask_lead_data(lead_data: Dict[str, Any], user_role: str, is_owner: bool, same_team: bool) -> Dict[str, Any]:
    """Applies field masking based on the role and ownership context."""
    if user_role in [UserRoleEnum.ADMIN.value, UserRoleEnum.MANAGER.value]:
        return lead_data
        
    masked_data = lead_data.copy()
    
    if user_role == UserRoleEnum.TEAM_LEAD.value:
        if not same_team:
            masked_data["phone"] = mask_phone(masked_data.get("phone", ""))
            masked_data["email"] = mask_email(masked_data.get("email", ""))
            masked_data.pop("notes", None)
            
    if user_role == UserRoleEnum.EXECUTIVE.value:
        if not is_owner:
            masked_data["phone"] = mask_phone(masked_data.get("phone", ""))
            masked_data["email"] = mask_email(masked_data.get("email", ""))
            masked_data.pop("notes", None)
            masked_data.pop("history", None)
            
    return masked_data

def mask_phone(phone: str) -> str:
    if not phone or len(phone) < 4: return "***"
    return phone[:3] + "*****" + phone[-4:]

def mask_email(email: str) -> str:
    if not email or "@" not in email: return "***"
    local, domain = email.split("@", 1)
    return local[0] + "***@" + domain

def check_permission(user_role: str, action: str) -> bool:
    role_rules = RBAC_MATRIX.get(user_role)
    if not role_rules:
        return False
    if "all" in role_rules["can"]:
        return True
    if action in role_rules["cannot"]:
        return False
    return action in role_rules["can"]
