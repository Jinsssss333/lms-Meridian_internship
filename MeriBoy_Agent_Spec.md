# MeriBoy LMS – Agent Implementation Spec

> Read this fully before touching any file.
> Backend: FastAPI + PostgreSQL + SQLAlchemy (async) + Celery
> Frontend: React + TypeScript + Vite + TanStack Query
> All existing code is well-structured — do NOT rewrite what works. Only add what's missing.

---

## CURRENT STATE AUDIT

### Backend – What Already Exists (DO NOT TOUCH)
- `app/models/__init__.py` — Full models: Lead, User, Team, LeadActivityLog, SLARule, CommissionSplit, PipelineEvent, EnrichmentQueue, FuzzyMatchReview, AssignmentEvent, WebhookEndpoint, WebhookDeliveryLog, ImportBatch, GracePeriodLog, Blacklist, DisposableDomain
- `app/routers/auth.py` — JWT auth, login, refresh, password reset
- `app/routers/leads.py` — Full CRUD, stage change, lock, opt-out, collaborator, activity log
- `app/routers/users.py` — List, create, update, deactivate users
- `app/routers/teams.py` — List, create, update teams
- `app/routers/reports.py` — Reports endpoints
- `app/routers/webhooks.py` — Webhook management
- `app/routers/imports.py` — Bulk CSV import
- `app/routers/pipeline_review.py` — Fuzzy matches, enrichment queue
- `app/engines/aging_engine.py` — Age clock engine
- `app/engines/sla_engine.py` — SLA clock engine
- `app/assignment/engine.py` — Weighted Round Robin assignment
- `app/webhooks/engine.py` — Webhook delivery
- `app/automation/notifications.py` — Notification system
- `app/pipeline/phone_transformer.py` — Phone normalization
- `alembic/` — Migrations already set up

### Frontend – What Already Exists (DO NOT TOUCH)
- `pages/LoginPage.tsx` — Login + forgot/reset password
- `pages/DashboardPage.tsx` — Stat cards + pipeline funnel + source matrix
- `pages/LeadsPage.tsx` — Lead list with filters
- `pages/LeadDetailPage.tsx` — Lead detail view
- `pages/ReportsPage.tsx` — Source Matrix, Pipeline Funnel, SLA Breaches, Aging Report tabs
- `pages/PipelineReviewPage.tsx` — Fuzzy Matches, Enrichment Queue, Global Stats tabs
- `pages/UsersPage.tsx` — Agents & Users list
- `pages/TeamsPage.tsx` — Teams card grid + create modal
- `pages/SettingsPage.tsx` — System config + webhooks
- `components/Layout/Sidebar.tsx` — Collapsible sidebar
- `components/Layout/TopBar.tsx` — Search + notifications + user menu
- `components/UI/StatCard.tsx`, `DataTable.tsx`, `Badge.tsx`
- `api/auth.ts`, `api/leads.ts`, `api/users.ts`, `api/reports.ts`, `api/client.ts`
- `hooks/useAuth.ts`, `hooks/useLeads.ts`, `hooks/useReports.ts`
- `types/index.ts` — Full TypeScript types
- `store/auth.tsx` — Auth context

---

## WHAT NEEDS TO BE BUILT

---

## BACKEND CHANGES

### B1. New Database Tables (add to `app/models/__init__.py`)

> ⚠️ **IMPORT ORDER IS CRITICAL**: Add this import at the top of the models file if not already present:
> ```python
> from sqlalchemy.dialects.postgresql import JSONB, UUID
> ```
>
> ⚠️ **MODEL DEFINITION ORDER**: Define models in this exact order to avoid FK circular dependency:
> `LeadSourceMaster` → `LeadForMaster` → `EmailTemplate` → `WhatsAppTemplate` → `Contact` → everything else

```python
# ─── Lead Source Master ────────────────────────────────────────────────────────
class LeadSourceMaster(Base):
    __tablename__ = "lead_source_master"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False, unique=True)
    default_followup_channel = Column(String(50), nullable=True)  # call/whatsapp/email
    daily_intake_cap = Column(Integer, nullable=True)
    weekly_intake_cap = Column(Integer, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_by_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

# ─── Lead For Master ───────────────────────────────────────────────────────────
class LeadForMaster(Base):
    __tablename__ = "lead_for_master"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False, unique=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_by_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

# ─── Email Templates ──────────────────────────────────────────────────────────
# MUST be defined before Contact (Contact has FK to this table)
class EmailTemplate(Base):
    __tablename__ = "email_templates"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title = Column(String(255), nullable=False)
    subject = Column(String(500), nullable=False)
    body_html = Column(Text, nullable=False)
    is_active = Column(Boolean, default=True)
    created_by_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

# ─── WhatsApp Templates ───────────────────────────────────────────────────────
# MUST be defined before Contact (Contact has FK to this table)
class WhatsAppTemplate(Base):
    __tablename__ = "whatsapp_templates"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    category = Column(String(100), nullable=False)
    title = Column(String(255), nullable=False)
    message = Column(Text, nullable=False)
    is_active = Column(Boolean, default=True)
    created_by_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

# ─── Role Permissions ─────────────────────────────────────────────────────────
class RolePermission(Base):
    __tablename__ = "role_permissions"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    role = Column(String(50), nullable=False)
    module = Column(String(100), nullable=False)  # leads, contacts, reports, etc.
    can_view = Column(Boolean, default=False)
    can_add = Column(Boolean, default=False)
    can_edit = Column(Boolean, default=False)
    can_delete = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    __table_args__ = (UniqueConstraint("role", "module", name="uq_role_module"),)

# ─── Menu Assignments ─────────────────────────────────────────────────────────
class MenuAssignment(Base):
    __tablename__ = "menu_assignments"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    role = Column(String(50), nullable=False)
    menu_key = Column(String(100), nullable=False)  # e.g. "leads.fresh_followup"
    is_visible = Column(Boolean, default=True)
    sort_order = Column(Integer, default=0)
    __table_args__ = (UniqueConstraint("role", "menu_key", name="uq_menu_role_key"),)

# ─── Contacts ─────────────────────────────────────────────────────────────────
class Contact(Base):
    __tablename__ = "contacts"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lead_source_id = Column(UUID(as_uuid=True), ForeignKey("lead_source_master.id"), nullable=True)
    lead_for_id = Column(UUID(as_uuid=True), ForeignKey("lead_for_master.id"), nullable=True)
    lead_priority = Column(String(20), default="Medium")  # High/Medium/Low
    lead_type = Column(String(20), default="self_sourced")  # self_sourced/assigned/imported
    contact_person = Column(String(255), nullable=False)
    company_name = Column(String(255), nullable=True)
    mobile = Column(String(20), nullable=False)
    whatsapp = Column(String(20), nullable=True)
    email = Column(String(255), nullable=True)
    address = Column(Text, nullable=True)
    country = Column(String(100), nullable=True)
    state = Column(String(100), nullable=True)
    city = Column(String(100), nullable=True)
    pincode = Column(String(20), nullable=True)
    reference_person = Column(String(255), nullable=True)
    reference_mobile = Column(String(20), nullable=True)
    business_card_path = Column(String(500), nullable=True)
    email_template_id = Column(UUID(as_uuid=True), ForeignKey("email_templates.id"), nullable=True)
    whatsapp_template_id = Column(UUID(as_uuid=True), ForeignKey("whatsapp_templates.id"), nullable=True)
    lead_status = Column(String(30), default="Open")  # Open/Close/Cancel
    allocated_to_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    added_by_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    opted_out = Column(Boolean, default=False)
    is_deleted = Column(Boolean, default=False)  # soft delete flag
    timezone = Column(String(100), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

# ─── Follow-ups ───────────────────────────────────────────────────────────────
class FollowUp(Base):
    __tablename__ = "followups"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    contact_id = Column(UUID(as_uuid=True), ForeignKey("contacts.id"), nullable=False)
    reporting_details = Column(Text, nullable=False)
    status = Column(String(50), nullable=False)  # Received/Not Received/Busy/Disconnected/Switch Off/Wrong Number
    lead_status = Column(String(30), nullable=False)  # Open/Interested/Not Interested/Close/Cancel/Callback
    next_followup_date = Column(DateTime(timezone=True), nullable=True)
    email_template_id = Column(UUID(as_uuid=True), ForeignKey("email_templates.id"), nullable=True)
    whatsapp_template_id = Column(UUID(as_uuid=True), ForeignKey("whatsapp_templates.id"), nullable=True)
    performed_by_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    is_overdue = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

# ─── Callback Schedules ───────────────────────────────────────────────────────
class CallbackSchedule(Base):
    __tablename__ = "callback_schedules"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    contact_id = Column(UUID(as_uuid=True), ForeignKey("contacts.id"), nullable=False)
    agent_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    scheduled_at = Column(DateTime(timezone=True), nullable=False)
    reminder_sent = Column(Boolean, default=False)
    acknowledged = Column(Boolean, default=False)
    outcome = Column(String(50), nullable=True)  # Completed/Missed/Rescheduled
    miss_reason = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

# ─── Task Category ────────────────────────────────────────────────────────────
class TaskCategory(Base):
    __tablename__ = "task_categories"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False, unique=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

# ─── Task Label ───────────────────────────────────────────────────────────────
class TaskLabel(Base):
    __tablename__ = "task_labels"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(100), nullable=False, unique=True)
    color = Column(String(20), nullable=False)  # hex color e.g. #FF5733
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

# ─── Tasks ────────────────────────────────────────────────────────────────────
class Task(Base):
    __tablename__ = "tasks"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title = Column(String(500), nullable=False)
    category_id = Column(UUID(as_uuid=True), ForeignKey("task_categories.id"), nullable=True)
    contact_id = Column(UUID(as_uuid=True), ForeignKey("contacts.id"), nullable=True)
    start_date = Column(DateTime(timezone=True), nullable=False)
    due_date = Column(DateTime(timezone=True), nullable=True)
    without_due_date = Column(Boolean, default=False)
    assigned_to_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    label_id = Column(UUID(as_uuid=True), ForeignKey("task_labels.id"), nullable=True)
    description = Column(Text, nullable=True)
    status = Column(String(30), default="Incomplete")  # Incomplete/Complete/Overdue
    created_by_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

# ─── Score Override Log ───────────────────────────────────────────────────────
class ScoreOverrideLog(Base):
    __tablename__ = "score_override_log"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lead_id = Column(UUID(as_uuid=True), ForeignKey("leads.id"), nullable=False)
    changed_by_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    old_score = Column(Integer, nullable=False)
    new_score = Column(Integer, nullable=False)
    reason = Column(Text, nullable=False)  # mandatory
    created_at = Column(DateTime(timezone=True), server_default=func.now())

# ─── Merge Audit Log ──────────────────────────────────────────────────────────
class MergeAuditLog(Base):
    __tablename__ = "merge_audit_log"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    primary_id = Column(UUID(as_uuid=True), ForeignKey("leads.id"), nullable=False)
    secondary_id = Column(UUID(as_uuid=True), nullable=False)  # archived UUID preserved
    merged_by_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    fields_carried_over = Column(JSONB, nullable=False)
    approval_note = Column(Text, nullable=False)  # mandatory
    created_at = Column(DateTime(timezone=True), server_default=func.now())

# ─── Agent Performance Scores ─────────────────────────────────────────────────
class AgentPerformanceScore(Base):
    __tablename__ = "agent_performance_scores"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    agent_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    week_start = Column(DateTime(timezone=True), nullable=False)
    contact_rate = Column(Float, default=0.0)
    conversion_rate = Column(Float, default=0.0)
    avg_time_to_first_contact_mins = Column(Float, default=0.0)
    sla_breach_count = Column(Integer, default=0)
    followup_compliance_pct = Column(Float, default=0.0)
    composite_score = Column(Float, default=0.0)
    routing_weight = Column(Float, default=1.0)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

# ─── Leave Calendar ───────────────────────────────────────────────────────────
class LeaveCalendar(Base):
    __tablename__ = "leave_calendar"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    agent_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    leave_start = Column(DateTime(timezone=True), nullable=False)
    leave_end = Column(DateTime(timezone=True), nullable=False)
    approved_by_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    is_approved = Column(Boolean, default=False)
    is_retroactive = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
```

### B2. Alembic Migration
After adding models, create a new migration:
```bash
alembic revision --autogenerate -m "add_master_crud_contacts_tasks_templates"
alembic upgrade head
```

### B3. New Routers to Create

Create these files in `app/routers/`:

#### `app/routers/master.py`
Endpoints:
```
GET    /master/lead-sources          – List (paginated + search, all roles)
POST   /master/lead-sources          – Create (Sales Head+ only)
PUT    /master/lead-sources/{id}     – Update (Sales Head+ only)
DELETE /master/lead-sources/{id}     – Soft delete/deactivate (Admin only)

GET    /master/lead-for              – List (all roles)
POST   /master/lead-for              – Create (Sales Head+ only)
PUT    /master/lead-for/{id}         – Update (Sales Head+ only)
DELETE /master/lead-for/{id}         – Deactivate (Admin only)
```

#### `app/routers/contacts.py`

> ⚠️ **ROUTE ORDER IS CRITICAL**: In FastAPI, static paths must be registered BEFORE dynamic `/{id}` paths.
> Define routes in this exact order to avoid `/fresh`, `/repeat`, `/today` being swallowed by `/{id}`:

```
GET    /contacts/fresh               – Contacts with no followups (define FIRST)
GET    /contacts/repeat              – Contacts with scheduled next followup (define FIRST)
GET    /contacts/today               – Today's followups for current agent (define FIRST)
GET    /contacts/bulk-followup       – Leads for bulk send (define FIRST)

GET    /contacts                     – List (paginated, filtered by allocated_to for agents)
POST   /contacts                     – Create contact
GET    /contacts/{id}                – Get contact detail
PUT    /contacts/{id}                – Update contact
DELETE /contacts/{id}                – Soft delete: set is_deleted=True (TL+ only)
POST   /contacts/bulk-delete         – Bulk soft delete by IDs (TL+ only)
POST   /contacts/import              – CSV import

GET    /contacts/{id}/followups      – List all followups for contact
POST   /contacts/{id}/followups      – Add followup
```

All list endpoints must filter out `is_deleted=True` records by default.

#### `app/routers/tasks.py`
Endpoints:
```
GET    /tasks                        – List tasks (agent sees own, TL sees team)
POST   /tasks                        – Create task
PUT    /tasks/{id}                   – Update task
DELETE /tasks/{id}                   – Delete task

GET    /tasks/categories             – List categories
POST   /tasks/categories             – Create category
PUT    /tasks/categories/{id}        – Update category
DELETE /tasks/categories/{id}        – Delete category

GET    /tasks/labels                 – List labels
POST   /tasks/labels                 – Create label
PUT    /tasks/labels/{id}            – Update label
DELETE /tasks/labels/{id}            – Delete label
```

#### `app/routers/templates.py`
Endpoints:
```
GET    /templates/email              – List email templates
POST   /templates/email              – Create
PUT    /templates/email/{id}         – Update
DELETE /templates/email/{id}         – Delete

GET    /templates/whatsapp           – List WhatsApp templates
POST   /templates/whatsapp           – Create
PUT    /templates/whatsapp/{id}      – Update
DELETE /templates/whatsapp/{id}      – Delete
```

#### `app/routers/permissions.py`
Endpoints:
```
GET    /permissions/{role}           – Get all permissions for a role (Admin only)
POST   /permissions/{role}           – Save/update permissions for a role (Admin only)
GET    /permissions/{role}/menu      – Get menu assignments for a role (Admin only)
POST   /permissions/{role}/menu      – Save menu assignments (Admin only)
```

### B4. Register New Routers in `app/main.py`
Add these lines to the existing router registrations:
```python
from app.routers import master, contacts, tasks, templates, permissions

app.include_router(master.router,      prefix=f"{API_PREFIX}/master",      tags=["Master Data"])
app.include_router(contacts.router,    prefix=f"{API_PREFIX}/contacts",    tags=["Contacts"])
app.include_router(tasks.router,       prefix=f"{API_PREFIX}/tasks",       tags=["Tasks"])
app.include_router(templates.router,   prefix=f"{API_PREFIX}/templates",   tags=["Templates"])
app.include_router(permissions.router, prefix=f"{API_PREFIX}/permissions", tags=["Permissions"])
```

### B5. Add to Existing `app/routers/leads.py`
Add these new endpoints to the existing leads router:
```
POST   /leads/{id}/score-override    – Override lead score (TL+ only, mandatory reason)
POST   /leads/{id}/rollback-stage    – Roll back pipeline stage (TL+ only, mandatory reason)
POST   /leads/{id}/anonymise         – GDPR anonymisation (Admin only)
```

**Score override logic:**
- Check caller role is TL or above
- Require non-empty `reason` in request body
- Check override count per lead per month (max 2 without Sales Head approval)
- Insert row into `score_override_log`
- Update `lead_score` and log to `lead_activity_log`

**Stage rollback logic:**
- Valid rollback paths: Negotiating→Interested, Interested→Contacted, Contacted→New
- Cannot rollback from Closed Won or Closed Lost
- Reset `sla_clock` to now for the new stage
- Recalculate `sla_deadline` based on SLARule for new stage
- Log to `lead_activity_log` with before/after state
- If 2+ rollbacks on same lead: flag for Sales Head review (log activity + set flag)

**GDPR anonymisation:**
- Admin only
- Set: `first_name = "DELETED_USER"`, `last_name = ""`, `email = "anon_{uuid}@deleted.com"`, `phone = "0000000000"`, `raw_phone = null`
- Keep all other fields intact
- Log erasure request to `lead_activity_log`

### B6. Add to Existing `app/routers/users.py`
Add these new endpoints:
```
GET    /users/{id}/performance       – Get agent performance scores (agent sees own, TL sees team)
POST   /users/{id}/leave             – Log leave for an agent (Manager+ only)
GET    /users/{id}/leave             – Get leave calendar for agent
```

### B7. Celery Tasks to Add in `celery_worker.py`

> ⚠️ All 4 tasks must have beat schedule entries (including `check_leave_clock_pause`).

```python
# Score decay job – runs daily at midnight
@celery_app.task
def run_score_decay():
    # For each active lead in Contacted/Interested/Negotiating:
    # Check if lead has progressed within decay window
    # If not: reduce score by decay rate, enforce floor
    # If hot lead drops below tier threshold: alert TL via notification

# Overdue followup marker – runs every 30 minutes
@celery_app.task
def mark_overdue_followups():
    # Find followups where next_followup_date < now and is_overdue = False
    # Set is_overdue = True

# Callback reminder – runs every minute
@celery_app.task
def fire_callback_reminders():
    # Find callbacks scheduled within 15 minutes
    # Send notification to agent
    # If callback passed 30 minutes and not acknowledged: SLA breach + TL alert

# Leave clock pause – runs every hour
@celery_app.task
def check_leave_clock_pause():
    # Find approved leaves currently active
    # For those agents' leads: don't update age_clock / sla_deadline
```

Beat schedule (all 4 tasks):
```python
beat_schedule = {
    "score-decay-daily":    {"task": "run_score_decay",          "schedule": crontab(hour=0, minute=0)},
    "overdue-followups":    {"task": "mark_overdue_followups",   "schedule": 1800.0},
    "callback-reminders":   {"task": "fire_callback_reminders",  "schedule": 60.0},
    "leave-clock-pause":    {"task": "check_leave_clock_pause",  "schedule": crontab(minute=0)},
}
```

### B8. Auth – Permission Middleware
In `app/auth/__init__.py`, add helper:
```python
async def check_module_permission(
    role: str,
    module: str,
    action: str,  # view/add/edit/delete
    db: AsyncSession
) -> bool:
    result = await db.execute(
        select(RolePermission).where(
            RolePermission.role == role,
            RolePermission.module == module
        )
    )
    perm = result.scalar_one_or_none()
    if not perm:
        return False
    return getattr(perm, f"can_{action}", False)
```

---

## FRONTEND CHANGES

### F1. New API Clients (create in `src/api/`)

#### `src/api/master.ts`
```typescript
import apiClient from './client';

export const masterApi = {
  // Lead Sources
  getLeadSources: (params?: Record<string, unknown>) => apiClient.get('/master/lead-sources', { params }),
  createLeadSource: (data: unknown) => apiClient.post('/master/lead-sources', data),
  updateLeadSource: (id: string, data: unknown) => apiClient.put(`/master/lead-sources/${id}`, data),
  deleteLeadSource: (id: string) => apiClient.delete(`/master/lead-sources/${id}`),

  // Lead For
  getLeadFor: (params?: Record<string, unknown>) => apiClient.get('/master/lead-for', { params }),
  createLeadFor: (data: unknown) => apiClient.post('/master/lead-for', data),
  updateLeadFor: (id: string, data: unknown) => apiClient.put(`/master/lead-for/${id}`, data),
  deleteLeadFor: (id: string) => apiClient.delete(`/master/lead-for/${id}`),
};
```

#### `src/api/contacts.ts`
```typescript
import apiClient from './client';

export const contactsApi = {
  getContacts: (params?: Record<string, unknown>) => apiClient.get('/contacts', { params }),
  createContact: (data: unknown) => apiClient.post('/contacts', data),
  updateContact: (id: string, data: unknown) => apiClient.put(`/contacts/${id}`, data),
  deleteContact: (id: string) => apiClient.delete(`/contacts/${id}`),
  bulkDelete: (ids: string[]) => apiClient.post('/contacts/bulk-delete', { ids }),
  importContacts: (formData: FormData) => apiClient.post('/contacts/import', formData),

  getFollowups: (contactId: string) => apiClient.get(`/contacts/${contactId}/followups`),
  addFollowup: (contactId: string, data: unknown) => apiClient.post(`/contacts/${contactId}/followups`, data),

  getFreshFollowups: (params?: Record<string, unknown>) => apiClient.get('/contacts/fresh', { params }),
  getRepeatFollowups: (params?: Record<string, unknown>) => apiClient.get('/contacts/repeat', { params }),
  getTodayFollowups: (params?: Record<string, unknown>) => apiClient.get('/contacts/today', { params }),
  getBulkFollowups: (params?: Record<string, unknown>) => apiClient.get('/contacts/bulk-followup', { params }),
};
```

#### `src/api/tasks.ts`
```typescript
import apiClient from './client';

export const tasksApi = {
  getTasks: (params?: Record<string, unknown>) => apiClient.get('/tasks', { params }),
  createTask: (data: unknown) => apiClient.post('/tasks', data),
  updateTask: (id: string, data: unknown) => apiClient.put(`/tasks/${id}`, data),
  deleteTask: (id: string) => apiClient.delete(`/tasks/${id}`),

  getCategories: () => apiClient.get('/tasks/categories'),
  createCategory: (data: unknown) => apiClient.post('/tasks/categories', data),
  updateCategory: (id: string, data: unknown) => apiClient.put(`/tasks/categories/${id}`, data),

  getLabels: () => apiClient.get('/tasks/labels'),
  createLabel: (data: unknown) => apiClient.post('/tasks/labels', data),
  updateLabel: (id: string, data: unknown) => apiClient.put(`/tasks/labels/${id}`, data),
};
```

#### `src/api/templates.ts`
```typescript
import apiClient from './client';

export const templatesApi = {
  getEmailTemplates: () => apiClient.get('/templates/email'),
  createEmailTemplate: (data: unknown) => apiClient.post('/templates/email', data),
  updateEmailTemplate: (id: string, data: unknown) => apiClient.put(`/templates/email/${id}`, data),
  deleteEmailTemplate: (id: string) => apiClient.delete(`/templates/email/${id}`),

  getWhatsAppTemplates: () => apiClient.get('/templates/whatsapp'),
  createWhatsAppTemplate: (data: unknown) => apiClient.post('/templates/whatsapp', data),
  updateWhatsAppTemplate: (id: string, data: unknown) => apiClient.put(`/templates/whatsapp/${id}`, data),
  deleteWhatsAppTemplate: (id: string) => apiClient.delete(`/templates/whatsapp/${id}`),
};
```

#### `src/api/permissions.ts`
```typescript
import apiClient from './client';

export const permissionsApi = {
  getPermissions: (role: string) => apiClient.get(`/permissions/${role}`),
  savePermissions: (role: string, data: unknown) => apiClient.post(`/permissions/${role}`, data),
  getMenuAssignments: (role: string) => apiClient.get(`/permissions/${role}/menu`),
  saveMenuAssignments: (role: string, data: unknown) => apiClient.post(`/permissions/${role}/menu`, data),
};
```

### F2. New Types (add to `src/types/index.ts`)
```typescript
// Lead type enum – used by Contact
export type LeadType = 'self_sourced' | 'assigned' | 'imported';

export interface LeadSource {
  id: string;
  name: string;
  default_followup_channel?: string;
  daily_intake_cap?: number;
  is_active: boolean;
  created_at: string;
}

export interface LeadFor {
  id: string;
  name: string;
  is_active: boolean;
  created_at: string;
}

export interface Contact {
  id: string;
  lead_source_id?: string;
  lead_for_id?: string;
  lead_priority: 'High' | 'Medium' | 'Low';
  lead_type: LeadType;
  contact_person: string;
  company_name?: string;
  mobile: string;
  whatsapp?: string;
  email?: string;
  address?: string;
  country?: string;
  state?: string;
  city?: string;
  pincode?: string;
  lead_status: string;
  allocated_to_id?: string;
  added_by_id?: string;
  is_deleted: boolean;
  created_at: string;
  updated_at: string;
}

export interface FollowUp {
  id: string;
  contact_id: string;
  reporting_details: string;
  status: string;
  lead_status: string;
  next_followup_date?: string;
  is_overdue: boolean;
  performed_by_id: string;
  created_at: string;
}

export interface Task {
  id: string;
  title: string;
  category_id?: string;
  contact_id?: string;
  start_date: string;
  due_date?: string;
  without_due_date: boolean;
  assigned_to_id: string;
  label_id?: string;
  description?: string;
  status: 'Incomplete' | 'Complete' | 'Overdue';
  created_at: string;
}

export interface TaskCategory {
  id: string;
  name: string;
  is_active: boolean;
}

export interface TaskLabel {
  id: string;
  name: string;
  color: string;  // hex e.g. #FF5733
  is_active: boolean;
}

export interface EmailTemplate {
  id: string;
  title: string;
  subject: string;
  body_html: string;
  is_active: boolean;
  created_at: string;
}

export interface WhatsAppTemplate {
  id: string;
  category: string;
  title: string;
  message: string;
  is_active: boolean;
  created_at: string;
}

export interface RolePermission {
  role: string;
  module: string;
  can_view: boolean;
  can_add: boolean;
  can_edit: boolean;
  can_delete: boolean;  // included – matches DB model
}
```

### F3. Update `src/App.tsx`
Add these new routes inside the existing protected `<Route path="/" ...>`:

```tsx
// Master Data
<Route path="master/lead-sources" element={<LeadSourcesPage />} />
<Route path="master/lead-for" element={<LeadForPage />} />

// Leads / Follow-ups
<Route path="leads/fresh" element={<FreshFollowupPage />} />
<Route path="leads/repeat" element={<RepeatFollowupPage />} />
<Route path="leads/bulk" element={<BulkFollowupPage />} />
<Route path="leads/today" element={<TodayFollowupPage />} />

// Tasks
<Route path="tasks" element={<TasksPage />} />
<Route path="tasks/categories" element={<TaskCategoryPage />} />
<Route path="tasks/labels" element={<LabelMasterPage />} />

// Templates
<Route path="templates/email" element={<EmailTemplatesPage />} />
<Route path="templates/whatsapp" element={<WhatsAppTemplatesPage />} />

// Admin
<Route path="admin/permissions" element={<AssignFunctionalityPage />} />
<Route path="admin/menu" element={<AssignMenuPage />} />
```

Also add the imports for all new page components at the top.

### F4. Update `src/components/Layout/Sidebar.tsx`
Replace the existing `navSections` array with this full structure:

```tsx
const navSections = [
  {
    title: 'Main',
    items: [
      { label: 'Dashboard', icon: LayoutDashboard, to: '/dashboard' },
    ],
  },
  {
    title: 'Leads',
    items: [
      { label: 'All Leads',          icon: UserCheck,   to: '/leads' },
      { label: 'Fresh Followup',     icon: Zap,         to: '/leads/fresh' },
      { label: 'Repeat Followup',    icon: RefreshCw,   to: '/leads/repeat' },
      { label: 'Bulk Followup',      icon: Send,        to: '/leads/bulk' },
      { label: 'My Today Followup',  icon: Calendar,    to: '/leads/today' },
    ],
  },
  {
    title: 'Tasks',
    items: [
      { label: 'Tasks List',     icon: CheckSquare, to: '/tasks' },
      { label: 'Task Category',  icon: Tag,         to: '/tasks/categories' },
      { label: 'Label Master',   icon: Bookmark,    to: '/tasks/labels' },
    ],
  },
  {
    title: 'Templates',
    items: [
      { label: 'Email Templates',    icon: Mail,          to: '/templates/email' },
      { label: 'WhatsApp Templates', icon: MessageCircle, to: '/templates/whatsapp' },
    ],
  },
  {
    title: 'Analytics',
    items: [
      { label: 'Reports',         icon: BarChart3,  to: '/reports' },
      { label: 'Pipeline Review', icon: GitBranch,  to: '/pipeline' },
    ],
  },
  {
    title: 'Master',
    roles: ['Admin', 'Sales Head', 'Manager'],
    items: [
      { label: 'Lead Source', icon: Globe,  to: '/master/lead-sources' },
      { label: 'Lead For',    icon: Target, to: '/master/lead-for' },
    ],
  },
  {
    title: 'Admin',
    roles: ['Admin'],
    items: [
      { label: 'Users',                icon: Users,      to: '/admin/users' },
      { label: 'Teams',                icon: UsersRound, to: '/admin/teams' },
      { label: 'Assign Functionality', icon: Shield,     to: '/admin/permissions' },
      { label: 'Assign Menu',          icon: Menu,       to: '/admin/menu' },
    ],
  },
];
```

Filter sections by role:
```tsx
const visibleSections = navSections.filter(section =>
  !section.roles || (user && section.roles.includes(user.role))
);
```

Add these lucide-react imports:
```tsx
import {
  RefreshCw, Send, Calendar, CheckSquare, Tag, Bookmark,
  Mail, MessageCircle, Globe, Target, Shield, Menu
} from 'lucide-react';
```

### F5. New Pages to Create

All new pages follow the same dark theme as existing pages. Use the existing `DataTable` component for list pages and existing `input`/`button` CSS classes for forms.

---

#### `src/pages/master/LeadSourcesPage.tsx`
```
List page:
- Title: "Lead Source"
- Add button (top right) → shows inline form or modal
- Table columns: SR No | Lead Source Name | Default Channel | Daily Cap | Status | Edit | Delete
- Search box top right
- Show X entries dropdown
- Pagination

Add/Edit form fields:
- Lead Source Name (text, required)
- Default Follow-Up Channel (select: Call/WhatsApp/Email/SMS)
- Daily Intake Cap (number, optional)
- Status (Active/Inactive)

Permissions: Show Add/Edit/Delete buttons only if user.role is 'Sales Head' or 'Admin'.
```

#### `src/pages/master/LeadForPage.tsx`
```
List page:
- Title: "Lead For"
- Table columns: SR No | Lead For Name | Status | Edit | Delete
- Add/Edit modal: Lead For Name + Status
- Same permission rules as Lead Source
```

#### `src/pages/contacts/FreshFollowupPage.tsx`
```
Title: "Fresh Follow-up"
Table columns: SR No | Allocated To | Company Name | Person Name | Mobile No | Lead For | Lead Source | Lead Status
- Search + pagination
- Click row or "Add Follow-up" button → navigate to AddFollowupPage for that contact
- Role scoping: agents see only their own. TL sees team. Admin/Head sees all.
```

#### `src/pages/contacts/RepeatFollowupPage.tsx`
```
Title: "Repeat Follow-up"
Table columns: SR No | Next FU Date | Next FU Time | Company | Person Name | Allocated To | Mobile No | Total Followup
- Overdue rows: show red dot indicator on SR No cell (is_overdue = true)
- Expandable row on click: shows Report Details, Last FU Date, Lead For, Lead Source, Lead Status, Lead Generate Date + "Add Follow-up" button
- "Add Follow-up" button → navigate to AddFollowupPage
```

#### `src/pages/contacts/AddFollowupPage.tsx`
```
Shows contact info card at top (read-only):
- Company Name | Person Name | Mobile | WhatsApp | Email | Lead Status | Lead Priority | Allocated To | Total Follow-up count

Form fields:
- Reporting Details* (textarea, required)
- Status (select: Received/Not Received/Busy/Disconnected/Switch Off/Wrong Number)
- Lead Status (select: Open/Interested/Not Interested/Close/Cancel/Callback)
- Next Follow-up Date (date picker)
- Next Follow-up Time (time picker)
- Email Template (select from email templates)
- WhatsApp Template (select from whatsapp templates)

Below form: previous followup history table
Columns: ID | FU Name | Details | FU Date | Next FU Date | Next FU Time | Status

Submit button: "Add Follow Up"
```

#### `src/pages/contacts/BulkFollowupPage.tsx`
```
Title: "Fresh Bulk Follow-up"
Table with checkboxes for bulk selection
Bulk action: Send WhatsApp Template or Email Template to selected contacts
Auto-suppression warning if opted-out contacts are selected (opted_out = true)
```

#### `src/pages/contacts/TodayFollowupPage.tsx`
```
Title: "My Today Follow-up"
Same table as Repeat Followup but filtered to:
- current logged-in agent only
- next_followup_date = today
```

#### `src/pages/tasks/TasksPage.tsx`
```
Title: "Tasks List"
Table columns: SR No | Task Title | Category | Contact | Start Date | Due Date | Assigned To | Label (colored pill) | Status | Edit | Delete
- Overdue rows highlighted in red
- Filters: Status, Category, Assigned Agent, Date Range
- Add button → AddTaskModal

AddTaskModal fields:
- Task Title* (text, required)
- Task Category (select from /tasks/categories)
- Contact (select from /contacts)
- Start Date* (date picker, required)
- Due Date* + "Without Due Date" checkbox
- Assigned To (agent select, role-scoped)
- Label (select from /tasks/labels, shows colored pill preview)
- Description (textarea)
- Status (Incomplete/Complete/Overdue)
```

#### `src/pages/tasks/TaskCategoryPage.tsx`
```
Title: "Task Category"
Table: SR No | Task Category | Status | Edit | Delete
Add/Edit form: Category Name + Status (Active/Inactive)
Add button top right
```

#### `src/pages/tasks/LabelMasterPage.tsx`
```
Title: "Label Master"
Table: SR No | Label Name | Color (colored circle swatch) | Status | Edit | Delete
Add/Edit form: Label Name + Color picker (HTML <input type="color">) + Status
```

#### `src/pages/templates/EmailTemplatesPage.tsx`
```
Title: "Email Templates"
Add Template button top right
Grid of template cards, each showing:
- Template title
- Subject line
- Body preview (truncated to 2 lines)
- Edit | Duplicate | Delete buttons

Add/Edit Template modal:
- Template Title (text, required)
- Subject Line (text, required)
- Body (textarea with HTML or install react-quill)
- Variable chips that insert at cursor position on click:
  [Name] [Email] [Mobile] [CompanyName] [LeadFor] [Sender_Name] [Sender_Mail] [Sender_Mobile]
- Preview button | Save button
```

#### `src/pages/templates/WhatsAppTemplatesPage.tsx`
```
Title: "WhatsApp Templates"
List table: SR No | Category | Title | Message Preview | Status | Edit | Delete

Create/Edit form:
- WhatsApp Category (select: Leads/Follow-up/Reminder/Promotional)
- Template Title (text, required)
- Text Message (textarea with live character count shown below)
- Variable tags shown below textarea – click to insert at cursor:
  [Name] [EmailId] [Mobileno] [Companyname] [Whatsappno] [Address] [State] [City] [Pincode]
  [LeadFor] [Sender_Name] [Sender_MailId] [Sender_Mobileno]
- Save button
```

#### `src/pages/admin/AssignFunctionalityPage.tsx`
```
Title: "Assign Functionality"
Role selector dropdown at top (Admin selects which role to configure)

Checkbox grid table:
- Columns: Module | VIEW | ADD | EDIT | DELETE
  (matches DB columns: can_view / can_add / can_edit / can_delete)
- Rows: Task Master | Leads | Manage Contact | Lead Source | Lead For | Reports | Webhooks | Users | Teams
- Row-level "ALL" checkbox toggles all 4 columns for that row

Save/Assign button at bottom

On save: POST /permissions/{role} with full permissions array
```

#### `src/pages/admin/AssignMenuPage.tsx`
```
Title: "Assign Menu"
Role selector at top

Left panel: full list of all menu items with checkboxes
Available items:
- Dashboard | All Leads | Fresh Followup | Repeat Followup | Bulk Followup | My Today Followup
- Tasks | Task Category | Label Master | Email Templates | WhatsApp Templates
- Reports | Pipeline Review | Lead Source | Lead For | Users | Teams
- Assign Functionality | Assign Menu | Settings

Right panel: "Active Menu" list showing currently assigned items (drag to reorder)

Buttons: "Add Menu" (moves checked items to active) | "Save Menu"

On save: POST /permissions/{role}/menu
```

### F6. Update `src/pages/LeadDetailPage.tsx`
Add two new action buttons (visible for TL+ only):

**Score Override button:**
- Opens modal with: New Score (number input) + Reason (textarea, required)
- Calls `POST /leads/{id}/score-override`
- Shows "Manual Override" badge on lead card after override

**Stage Rollback button:**
- Only shows if current stage is Contacted, Interested, or Negotiating
- Opens modal with: Target Stage (dropdown of valid rollback targets) + Reason (textarea, required)
- Calls `POST /leads/{id}/rollback-stage`
- Shows rollback warning banner if 2+ rollbacks already logged for this lead

---

## SECURITY REMINDERS FOR AGENT

1. All new endpoints must use existing auth dependencies from `app/auth/__init__.py`
2. Use `require_admin` for admin-only endpoints
3. Use `require_sales_head_plus` for manager-level endpoints
4. Use `require_tl_plus` for TL-level endpoints
5. Use `get_current_user` for all other authenticated endpoints
6. Data scoping: in contacts and tasks list endpoints, if `current_user.role == "Sales Executive"`, filter by `allocated_to_id == current_user.id`
7. Never return `hashed_password` in any user response schema
8. File uploads (business card): validate MIME type + max 5MB + save to `/uploads/` outside web root
9. All contact list/detail queries must add `where Contact.is_deleted == False` filter

---

## BUILD ORDER (follow exactly)

1. Add required imports (`JSONB`, `UUID`) to `app/models/__init__.py`
2. Add all new models in the correct order: `LeadSourceMaster` → `LeadForMaster` → `EmailTemplate` → `WhatsAppTemplate` → `Contact` → remaining models
3. Run alembic migration
4. Create `app/routers/master.py` and test endpoints
5. Create `app/routers/contacts.py` — define static routes (`/fresh`, `/repeat`, `/today`, `/bulk-followup`) BEFORE `/{id}` routes
6. Create `app/routers/tasks.py` and test endpoints
7. Create `app/routers/templates.py` and test endpoints
8. Create `app/routers/permissions.py` and test endpoints
9. Add score-override, rollback-stage, anonymise endpoints to `app/routers/leads.py`
10. Register all new routers in `app/main.py`
11. Add all 4 Celery tasks + all 4 beat schedule entries in `celery_worker.py`
12. Add `LeadType` type and all new TypeScript interfaces to `src/types/index.ts`
13. Create all new API clients in `src/api/`
14. Update `src/App.tsx` with new routes
15. Update `src/components/Layout/Sidebar.tsx` with new navigation structure and lucide imports
16. Create all new page components
17. Test role-based visibility in sidebar
18. Test data scoping (agent sees only own data)
19. Test soft delete — deleted contacts must not appear in any list
