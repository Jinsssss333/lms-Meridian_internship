# MeriBoy LMS — Complete Build Specification
> Full-stack reference document covering frontend CRUD, backend architecture, database design, edge cases, and security.
> Compiled from: UI comparison analysis + PDF build-phase analysis (Jins Jose, Meridian IT Solutions, June 2026)

---

## PART 1 — DATABASE ARCHITECTURE

### 1.1 Core Rules
- Use **PostgreSQL** — handles 25L+ rows, fast with proper indexing
- **UUID** for every lead — system-generated, syncs with any CRM without duplicates
- **Flat schema only** — no nested structures, maps directly to Salesforce/HubSpot/Zoho
- `UNIQUE` constraint on `phone + email` — deduplication enforced at DB layer
- **Index** `email` and `phone` columns — critical for query performance at scale
- **Never hard delete** — use `status`: Active / Archived / Blacklisted / Terminated / Recycling
- **Append-only activity logs** — every call, note, status change = new row with timestamp. Old rows read-only.

### 1.2 Mandatory Lead Record Fields
| Field | Purpose |
|-------|---------|
| `uuid` | System-generated unique ID |
| `first_touch_source` | Channel that first generated this lead — never changes after set |
| `last_touch_source` | Channel that triggered final form submission |
| `lead_type` | Paid (company-owned) or Self-Sourced (agent-earned) — drives all reassignment logic |
| `consent_timestamp` | Legal requirement — when lead gave consent |
| `consent_channel` | Platform where consent was given |
| `age_clock` | Timestamp of last meaningful contact — not just last record update |
| `contact_lock_status` | Locked / Unlocked — prevents two agents calling simultaneously |
| `contact_lock_expires_at` | Auto-releases lock after 4 hours |
| `contact_preference` | Call / WhatsApp / Email / SMS |
| `preferred_contact_window` | Morning / Afternoon / Evening / Anytime |
| `lead_score` | Integer — updated dynamically |
| `crm_sync_status` | Pending / Synced / Retrying / Failed |
| `re_engagement_source` | Campaign that brought a cold/archived lead back |
| `re_engagement_date` | Timestamp of re-entry into active pipeline |
| `re_engagement_count` | How many times lead has been recycled |
| `primary_owner_id` | Agent with full control |
| `secondary_collaborator_id` | Agent who can log notes only |
| `timezone` | Derived from phone prefix or stated location at intake |

### 1.3 Activity Log Table (append-only)
Every row is immutable after insert:
- `lead_id`, `action_type`, `performed_by`, `timestamp`, `old_value`, `new_value`, `notes`

### 1.4 Merge Audit Log Table (immutable)
| Field | Content |
|-------|---------|
| `primary_id` | UUID of record kept |
| `secondary_id` | UUID of record archived as Archived-Merged |
| `merged_by` | User ID of TL/manager who approved |
| `merge_timestamp` | Exact datetime |
| `fields_carried_over` | JSON — full field-by-field record |
| `approval_note` | Mandatory free-text reason |

---

## PART 2 — LEAD INGESTION & CLEANING PIPELINE

All 7 steps run as **background workers** — never inline with form submission.

| Step | Filter | What It Checks | On Fail |
|------|--------|---------------|---------|
| 1 | Exact Duplicate Check | Phone + email against existing DB records | Block — log new source as activity on original |
| 2 | Regex Validation | Invalid phone patterns, test emails, nonsense names | Flag as Trash — skip assignment |
| 3 | Disposable Email Block | Email domain against blocklist (mailinator, 10minutemail) | Flag as Trash — skip assignment |
| 4 | Fuzzy Duplicate Match | Name + phone similarity (Levenshtein 90%+) | Flag for manual merge review |
| 5 | Completeness Check | Mandatory fields: name, phone, source, one qualifier | Route to Data Enrichment Bucket |
| 6 | Consent Check | Consent timestamp must exist | Hold from assignment until consent logged |
| 7 | Lead Scoring | Score based on source type and form data | Route to correct team queue by score tier |

**Background Queue:** Python (FuzzyWuzzy) for Steps 1 & 4 fuzzy matching.

---

## PART 3 — ASSIGNMENT & ROUTING LOGIC

| Rule | Detail |
|------|--------|
| Weighted Round-Robin | Team Share = Team Size ÷ Total Active Agents. Recalculates dynamically. |
| Max Active Leads Cap | If agent hits cap, skip in queue. Prevents overloading. |
| Score-tier routing first | High score leads → senior agents. Never send hot lead to junior just because they're next. |
| Webhook-based routing | When lead status = Ready for Assignment, webhook fires and triggers assignment engine. |
| CRM-agnostic REST APIs | Never hardcode to one CRM. Plug-and-play for Salesforce / HubSpot / Zoho. |
| 5-minute rule for paid leads | Hard system constraint — not a guideline. Auto-flag red after 1 hour. |

---

## PART 4 — ROLE-BASED ACCESS CONTROL (RBAC)

### 4.1 Role Hierarchy
| Role | Can Do | Cannot Do |
|------|--------|-----------|
| Admin | Full system access — schema, API config, user management, blacklist control | Nothing restricted |
| Manager / Sales Head | Full team visibility, approve blacklisting, override grace limits, all reports | Change DB schema, manage API keys |
| Team Lead | View all team leads, reassign within team, approve grace extensions, bulk actions | Delete records, access other teams, change system config |
| Agent / Sales Executive | View own leads, log calls, update stage, add notes | Reassign leads, view other agents' leads, delete records |

### 4.2 Special Ownership Rules
- When a TL transfers teams: re-point `assigned_tl_id` foreign key — never move data between tables
- Multi-agent leads: `primary_owner_id` (full control) + `secondary_collaborator_id` (log notes only)
- Commission split must be logged **BEFORE** secondary collaborator is added — not after deal closes
- Agent account **cannot be deleted** until all leads are formally reassigned — enforced as system constraint

### 4.3 Per-Role Data Scoping
- Admin: sees all data
- Sales Head: sees all leads under their hierarchy
- TL: sees only their team's leads
- Agent: sees only their own assigned leads — SQL-level filtering by `allocated_to`

---

## PART 5 — TIMING, AGING & SLA ENGINE

Two completely separate timers run in parallel on every lead:

| Timer | Measures | Resets When |
|-------|----------|-------------|
| Age Clock | Total time since last meaningful contact | Agent logs a call outcome — not just opening the record |
| SLA Clock | Time lead has been stuck in current pipeline stage | Lead moves to the next stage |

### SLA Time Limits by Stage
| Stage | Max Time | Breach Action |
|-------|----------|--------------|
| New | 24 Hours | No first contact logged → auto-escalate to TL |
| Contacted | 5 Days | Not progressed → TL reviews agent notes |
| Interested | 7 Days | No meeting/proposal scheduled → senior agent assist triggered |
| Negotiating | 14 Days | Deal stalling → senior management review |
| Follow-Up Promised | Same Day (EOD) | Missed callback → immediate red flag on dashboard |

---

## PART 6 — STATE MACHINE TRANSITION MATRIX

Every stage change **must pass through a backend validator** before being applied.

**Forward transitions (any role):**
New → Contacted → Interested → Negotiating → Closed Won / Closed Lost

**Backward/Rollback (TL+ only, mandatory reason):**
Negotiating → Interested | Interested → Contacted | Contacted → New

**Terminal states:** Closed Won and Closed Lost **cannot** be rolled back — use Recycling status for re-entry.

On rollback: downstream scheduled follow-ups for that stage are auto-archived.
2+ rollbacks on same lead → Sales Head review automatically triggered.

---

## PART 7 — SIDEBAR NAVIGATION (Frontend Structure)

Sidebar must respect role-based visibility. Each role sees only their allowed menu items.

```
MAIN
  - Dashboard

LEADS
  - All Leads
  - Fresh Followup
  - Repeat Followup
  - Bulk Followup
  - My Today Followup

TASKS
  - Tasks List
  - Task Category
  - Label Master

TEMPLATES
  - Email Templates
  - WhatsApp Templates

MASTER (Sales Head+ only)
  - Lead Source
  - Lead For
  - Role Master
  - Lead Priority Master

ADMIN (Admin only)
  - Users / Agents
  - Teams
  - Assign Functionality
  - Assign Menu

ANALYTICS
  - Reports
  - Pipeline Review

SETTINGS (Admin only)
```

- Active item: filled indigo/purple background
- Collapsible sidebar with icon-only mode
- Section labels (MAIN, LEADS, etc.) as small uppercase dividers

---

## PART 8 — MASTER DATA CRUD PAGES

Each master page must have:
- List table: SR No | Value | Status | Edit | Delete
- "Show X entries" dropdown (10/25/50)
- Search box (top right)
- Previous / Next pagination
- Add button (top right)

### 8a. Lead Source
- Fields: Lead Source Name, Status (Active/Inactive), **Default Follow-Up Channel** (mapped per source)
- Role access: Admin + Sales Head can add/edit/delete. TL and below: read-only.

**Default Follow-Up Channel mapping (enforced at intake):**
| Lead Source | Default Channel |
|-------------|----------------|
| Google / Meta Paid Ad | WhatsApp first, then call if no reply in 2 hours |
| Walk-In / Mall Stall | Call immediately |
| Website Contact Form | Email first, then WhatsApp after 24 hours |
| WhatsApp Click-to-Chat Ad | WhatsApp only — no calls without consent |
| Referral | Call immediately |
| Cold Call / Field Outbound | Call-first — no automated messages before first human contact |
| Event / Seminar Walk-In | Email summary first, then WhatsApp after 48 hours |

### 8b. Lead For (Product/Service)
- Fields: Lead For Name, Status
- Same role access as Lead Source

### 8c. Role Master
- Fields: Role Name, Status
- Admin only

### 8d. Lead Priority Master
- Values: High / Medium / Low (configurable)
- Admin only

---

## PART 9 — EMPLOYEE / USER MANAGEMENT

### Employee List Page
Columns: SR No | Photo | Name | Head/Reporting To | Designation | Email | Mobile | Role | Active Leads | Routing Status | Status | Edit | Delete

### Add/Edit Employee Form (two-column layout)
**Left:** Employee Name* | Designation* | Password* (+ Generate + show/hide) | Address | Facebook | LinkedIn | Website

**Right:** Role Name* (dropdown) | Email ID* | Mobile No* | Upload Photo | Instagram | Twitter | Status

### Security Rules
- Passwords: bcrypt hashed — never stored plain
- Only Admin can reset another user's password
- Each user can change only their own password
- Agent **cannot be deleted** while they have active leads — enforced at backend

---

## PART 10 — CONTACTS / LEADS MODULE

### Contact List Page
Columns: SR No | ☐ (bulk select) | Total FU | Company Name | Person Name | Added By | Allocated To | Mobile No | Lead For | Priority | Status | Edit | Delete

- Bulk select + bulk Delete + Import (CSV)
- Color-coded priority badges (High=red, Medium=amber, Low=green)
- Expandable rows showing last follow-up + "Add Follow-up" button

### Add Contact Form (multi-section)
**Section 1 — Lead Info:** Lead Source* | Lead For* | Lead Priority* | lead_type (Paid/Self-Sourced)*

**Section 2 — Contact:** Contact Person* | Company | Mobile* | WhatsApp | Email

**Section 3 — Address:** Full Address | Country | State | City | Pincode

**Section 4 — Reference:** Reference Person Name | Reference Mobile

**Section 5 — Files:** Upload Business Card | Email Template (select) | WhatsApp Template (select)

**Section 6 — Status:** Lead Status | Allocated To (role-scoped dropdown)

---

## PART 11 — FOLLOW-UP MODULE

### Fresh Followup
Leads with no follow-up done yet.
Table: SR No | Allocated To | Company | Person | Mobile | Lead For | Source | Status

### Repeat Followup
Table: SR No | Next FU Date (red if overdue) | Next FU Time | Company | Person | Allocated To | Mobile | Total FU

Expandable row: Report Details | Last FU Date | Lead For | Lead Source | Lead Status | Lead Generate Date → "Add Follow-up" button

### Bulk Followup
Select multiple leads → send bulk WhatsApp/Email template with auto-suppression check (see Part 16, Case 11).

### My Today Followup
Filtered to current logged-in agent's leads due today.

### Add Follow-up Form
- Lead info card at top (read-only): Company, Person, Mobile, WhatsApp, Email, Status, Priority, Allocated To, Total FU count
- Fields: Reporting Details* | Status (Received/Not Received/Busy/etc.) | Lead Status | Next FU Date | Next FU Time | Email Template | WhatsApp Template
- Previous follow-up history table below form

---

## PART 12 — CALLBACK SCHEDULING

When agent logs a callback commitment, system:
1. Creates timestamped slot
2. Blocks it in agent queue
3. Fires reminder 15 minutes before (cannot be dismissed without acknowledgement)
4. At callback time: lead auto-elevated to top of agent's active queue
5. 30 min after miss: SLA breach flagged, TL notified, agent must log mandatory reason

---

## PART 13 — TASKS MODULE

### Task Category Page
List: SR No | Task Category | Status | Edit | Delete
Add form: Category Name + Status

### Label Master Page
List: SR No | Label Name | Color | Status | Edit | Delete
Add form: Label Name + Color picker + Status

### Tasks List Page
Table: SR No | Task Title | Category | Contact | Start Date | Due Date | Assigned To | Label | Status | Edit | Delete
- Filters: status, category, assigned agent, date range
- Overdue tasks highlighted in red

### Add Task Form
Task Title* | Task Category | Contact (from contacts) | Start Date* | Due Date* (+ "Without Due Date" checkbox) | Assigned To (role-scoped) | Label | Description (rich text) | Status

---

## PART 14 — EMAIL & WHATSAPP TEMPLATES

### Email Templates
- Grid of thumbnail preview cards
- Add/Edit: Title | Subject | Rich text editor | Variable tags: [Name] [Email] [Mobile] [CompanyName] [LeadFor] [Sender_Name] [Sender_Mail] [Sender_Mobile]
- Preview button | Save | Duplicate | Delete

### WhatsApp Templates
- List: SR No | Category | Title | Message Preview | Status | Edit | Delete
- Create form: Category | Title | Message textarea (with character count)
- Variables: [Name] [EmailId] [Mobileno] [Companyname] [Whatsappno] [Address] [State] [City] [Pincode] [LeadFor] [Sender_Name] [Sender_MailId] [Sender_Mobileno]

---

## PART 15 — ASSIGN FUNCTIONALITY & ASSIGN MENU

### Assign Functionality (Admin only)
Checkbox grid per role:

| Module | ALL | ADD | EDIT |
|--------|-----|-----|------|
| Task Master | ☐ | ☐ | ☐ |
| Leads | ☐ | ☐ | ☐ |
| Manage Contact | ☐ | ☐ | ☐ |
| Lead Source | ☐ | ☐ | ☐ |
| Lead For | ☐ | ☐ | ☐ |
| Reports | ☐ | ☐ | ☐ |
| ... | ... | ... | ... |

### Assign Menu (Admin only)
- Left panel: full menu list with checkboxes
- Right panel: drag-and-drop delete zone
- Checked items = visible in sidebar for that role

---

## PART 16 — EDGE CASE IMPLEMENTATIONS (All 15)

### Case 01 — Lead Temperature Decay
Background job runs daily. Score decreases if lead doesn't progress:
| Stage | Decay Starts After | Rate | Floor |
|-------|--------------------|------|-------|
| Contacted | 3 days no progression | -5/day | 10 |
| Interested | 5 days no meeting | -8/day | 20 |
| Negotiating | 7 days no update | -3/day | 40 |
TL alerted when hot lead drops below tier threshold. Decay paused during Grace Period & Agent Leave.

### Case 02 — Channel-Specific Follow-Up
Map default follow-up channel to every lead source at intake (see Part 8a table). Agent can override after first contact.

### Case 03 — Cross-Campaign Identity Deduplication
When duplicate detected across campaigns: preserve BOTH campaign source tags on original record as activity log entries. One record, full attribution. `first_touch_source` never changes after set.

### Case 04 — Agent Performance Scoring
6 KPIs tracked weekly: Contact Rate | Conversion Rate | Avg Time to First Contact | SLA Breach Frequency | Follow-Up Compliance | Score Accuracy. Routing weight within team tier proportional to individual score. Below threshold for 2 weeks → TL Review flag.

### Case 05 — Lead Intake Capping by Source
TL/Manager sets daily or weekly intake cap per source. Leads beyond cap → Pending Queue (not dropped). TL alerted at 80% of cap. Manager can override manually.

### Case 06 — Time-Zone & Business Hours Enforcement
`timezone` field on every lead (auto-detected from phone prefix). Automated messages suppressed outside lead's local 9am-8pm window. Messages queued, never cancelled. Urgent paid leads bypass window restriction.

### Case 07 — Re-engagement Campaign Tracking
When archived lead re-enters: tag `re_engagement_source` separately from `first_touch_source`. Track `re_engagement_date` and `re_engagement_count`. Full attribution chain preserved.

### Case 08 — Lead Merge Audit Trail
Every merge generates immutable log (see Part 1.4). Cannot be deleted/edited by ANY role including Admin. If same phone/email re-enters after merge → linked to merged record.

### Case 09 — Callback Scheduling
See Part 12 above. Every callback: slot created | 15-min reminder fires | breach if missed 30 min after | TL notified | agent logs mandatory reason.

### Case 10 — Lead Handoff Quality Check
Receiving agent must formally acknowledge receipt:
| Lead Type | Window | On Miss |
|-----------|--------|---------|
| Active lead | 4 hours | TL alerted, escalated |
| Paid/critical | 1 hour | TL alerted immediately |
Acknowledgement = agent opens record AND logs a planned next action (not just opening). Stored in activity log: `received_by`, `acknowledged_at`, `planned_next_action`.

### Case 11 — Outbound Campaign Suppression List
Before ANY bulk send, auto cross-check all 4 lists:
1. Blacklist → silently removed
2. Opt-Out / STOP List → silently removed, compliance log entry
3. National DND Registry → removed from calls, kept for email/WhatsApp if consent exists
4. Active Pipeline (Negotiating/Interested) → removed from generic campaign, agent notified

Cannot be skipped by any role.

### Case 12 — Lead Score Override & Audit
TL+ only can override. Mandatory reason required. Immutable audit log: `changed_by | old_score | new_score | reason | timestamp`. Visual override badge on lead card. Max 2 overrides per lead per month without Sales Head approval. Overridden scores still decay normally.

### Case 13 — Pipeline Stage Rollback
See Part 6 (State Machine). TL+ only, mandatory reason, SLA clock resets for rolled-back stage. Appears as negative transition in pipeline analytics.

### Case 14 — Holiday & Leave Calendar Integration
When approved leave logged: Age + SLA clocks pause for all that agent's leads. Urgent/paid leads auto-flagged to TL. On return: clocks resume, dashboard shows paused-period indicator. Manager can enter leave retroactively — system recalculates aging. Unplanned absence: clocks continue, TL inactivity alert at 2 days.

### Case 15 — Webhook Failure Handling
Retry queue with exponential backoff:
| Attempt | Retry Delay | Status | Alert |
|---------|-------------|--------|-------|
| 1 | Immediate | Pending | None |
| 2 | 1 min | Retrying | None |
| 3 | 5 min | Retrying | None |
| 4 | 15 min | Retrying | Admin notified |
| 5 | 1 hour | Retrying | Admin + Manager |
| 6 Final | No more | FAILED | Admin + Manager + escalation ticket |
Dashboard: Sync Health widget shows Pending/Retrying/Failed counts in real time.

---

## PART 17 — CRITICAL ADDITIONAL FINDINGS

### Finding 1 — Concurrency & Race Conditions
Use `SELECT * FROM leads WHERE id=? FOR UPDATE` (pessimistic locking) or atomic UPDATE: `SET lock='Locked' WHERE lock='Unlocked'` — if 0 rows affected, lock already taken. Lock auto-expires after 4 hours via `contact_lock_expires_at`.

### Finding 2 — Token Bucket Rate Limiting
Redis Token Bucket on the public ingestion endpoint. Enforce per API key AND per source domain. Sits before async queue. Returns 429 with `Retry-After` header for legitimate clients.

### Finding 3 — State Machine Backend Guard
See Part 6. Every state change request passes through validator before being applied. Invalid transitions return HTTP 422 with reason. Backend enforced — not just frontend UI controls.

### Finding 4 — Real-Time Notifications (WebSockets)
HTTP polling (60s) is unacceptable for 5-minute paid lead SLA — up to 20% of window lost before agent sees lead. Implement Laravel Echo + Pusher or Socket.io. Sub-1-second delivery from routing engine to agent browser alert.

### Finding 5 — GDPR Right to be Forgotten vs Immutable History
**Never hard delete.** On erasure request: anonymise PII fields only.
- `name` → `DELETED_USER`
- `email` → `anon_XXXXX@deleted.com`
- `phone` → `0000000000`
- All non-PII (score, source, stage history, timestamps) remain intact for analytics.
- Erasure request itself logged as immutable audit entry.
- Blacklisted records: anonymise PII but keep phone/email **hash** to continue blocking if same contact re-enters.

---

## PART 18 — DATA SECURITY REQUIREMENTS

- All passwords: bcrypt hashed, minimum 8 chars enforced
- JWT tokens: short expiry (15 min access + refresh token)
- Every API endpoint: role-based permission check **server-side** — not just frontend
- Data scoping: SQL-level filtering by `allocated_to` — agents cannot query other agents' leads
- Audit log: every create/edit/delete logged with user ID + timestamp
- No sensitive data in frontend state or localStorage
- HTTPS only in production
- File uploads: validated file type + size limit, stored outside web root
- Webhook signatures: validate incoming webhook payloads with HMAC signature

---

## PART 19 — DASHBOARD

### Global Stats Row
Total Leads | New Today | Hot Leads | SLA Breached | Age Breached | Avg Sync Failures

### Per-Agent Performance Section
Role-scoped visibility (Admin sees all, TL sees team, Agent sees self):
- Agent name + avatar + role badge
- Fresh Followup | Team Contact | My Contact
- Today Followup | Today Completed FU | Open Lead | Close Lead | Cancel Lead | Lapsed Followup
- Completed Task | Incomplete Task | Overdue Task

### Charts
- Company Pipeline Funnel (horizontal bar by stage)
- Source Performance Matrix (table: source | leads | avg score | conv%)
- Source Performance bar chart (per team)

---

## PART 20 — SETTINGS PAGE (Admin Only)

### System Configuration (read-only display cards)
Fuzzy Match Threshold | Paid Lead SLA | Grace Period Limit | Hot Lead Threshold | Assignment Formula | Daily Digest time

### Webhook Configuration
Table: Name | URL | Events | Active toggle | Add / Remove

### Account Settings
Company name | Logo upload | Timezone | Business hours

---

## PART 21 — REPORTS & ANALYTICS

### Volume Metrics
- Source performance: total leads / contacted% / converted% / avg score per channel
- Pipeline funnel view — drop-off between every stage
- Total leads ingested by source and time period
- Daily aging digest (auto-generated every morning for TLs)

### Quality Metrics
- Contact rate per agent
- Conversion rate per stage
- Avg time to first contact per agent
- Follow-up compliance percentage
- SLA breach frequency per agent

### Report Tabs
Source Matrix | Pipeline Funnel | SLA Breaches | Aging Report

---

## PART 22 — TECH STACK REFERENCE

| Layer | Technology |
|-------|------------|
| Backend | Python (FastAPI) or PHP (Laravel) |
| Database | PostgreSQL |
| Background Jobs | Celery (Python) or Laravel Queue |
| Fuzzy Matching | FuzzyWuzzy / RapidFuzz (Python) |
| Rate Limiting | Redis Token Bucket |
| Real-Time | Laravel Echo + Pusher or Socket.io |
| Frontend | React + TypeScript |
| Auth | JWT (short expiry + refresh token) |

---

## PART 23 — BUILD PRIORITY ORDER

| Priority | Module |
|----------|--------|
| 🔴 Critical | Database schema with all mandatory fields |
| 🔴 Critical | Role & Permission system — backend enforcement |
| 🔴 Critical | Lead ingestion 7-step pipeline (background workers) |
| 🔴 Critical | State machine transition validator |
| 🔴 Critical | Concurrency locking (SELECT FOR UPDATE) |
| 🔴 Critical | Master CRUD (Lead Source, Lead For, Role Master) |
| 🔴 Critical | Employee/User management + secure password handling |
| 🔴 Critical | Contacts module + full add form + bulk actions |
| 🟠 High | Follow-up subpages (Fresh, Repeat, Bulk, Today) |
| 🟠 High | Assign Functionality + Assign Menu pages |
| 🟠 High | Tasks module (Category, Label, List, Add form) |
| 🟠 High | SLA + Age Clock dual timer engine |
| 🟠 High | Webhook retry queue (Case 15) |
| 🟠 High | Real-time WebSocket notifications (Finding 4) |
| 🟡 Medium | Lead score decay background job (Case 01) |
| 🟡 Medium | Campaign suppression list checks (Case 11) |
| 🟡 Medium | Callback scheduler (Case 09) |
| 🟡 Medium | Email Templates module |
| 🟡 Medium | WhatsApp Templates module |
| 🟡 Medium | Lead intake capping by source (Case 05) |
| 🟡 Medium | Timezone enforcement (Case 06) |
| 🟡 Medium | Dashboard per-agent performance rows |
| 🟡 Medium | Redis Token Bucket rate limiter (Finding 2) |
| 🟢 Later | Re-engagement tracking (Case 07) |
| 🟢 Later | Agent performance scoring engine (Case 04) |
| 🟢 Later | Holiday & leave calendar integration (Case 14) |
| 🟢 Later | GDPR anonymisation endpoint (Finding 5) |
| 🟢 Later | Settings page full implementation |
| 🟢 Later | Audit log viewer UI |
| 🟢 Later | Reports & Analytics full implementation |

---

## PART 24 — ADDITIONAL SYSTEM LOOPHOLES & FIXES (Sections 6–13)

### Loophole 6 — Dead Agent Feedback Loop (KPI Routing)
**Problem:** Agent goes on leave, score drops. Routing engine reads raw score → agent starved of leads on return with no recovery path.
**Fix:** Use a 3-week rolling average for routing weight instead of last week's raw score. TL can manually reset an agent to "Baseline Score" (default: 70) when returning from absence. Never let routing weight drop below a minimum floor (e.g. 0.3).

---

### Loophole 7 — TL Blind-Review on Fuzzy Merge (Cross-Channel Identity)
**Problem:** TL reviewing an 80–99% match sees masked data from Team B — lacks context to make accurate decision, risks false merges.
**Fix:** Create a dedicated TL Blind-Review UI that bypasses individual agent masking exclusively for the TL/Manager reviewing the merge card. Show both records side-by-side. Use `parent_lead_id` pointer instead of destructive merge — merge can be instantly undone.

---

### Loophole 8 — WebSocket ACK Gap (Real-Time Lead Decay / SLA Timer)
**Problem:** Paid lead routed to agent whose browser has a brief disconnect. WebSocket push fails silently. System red-flags agent at 5 minutes for a lead they never saw.
**Fix:** Implement Receipt ACK Loop. Do NOT start the 5-minute SLA timer when backend sends the lead. Start it only when the agent's browser sends back an explicit `client_received_ack` signal via WebSocket. If no ACK within 30 seconds of routing → pull lead back and re-route to next available agent.

---

### Loophole 9 — Copy-Paste Phone Bypass (Agent Adoption)
**Problem:** Raw phone number visible in frontend HTML → agents copy it to personal devices, bypass VOIP logging entirely.
**Fix:** Never render raw phone number strings in the frontend. Replace with a "Call" button that triggers a backend API call to your VOIP provider (Twilio WebRTC). System bridges the call programmatically. Agent never sees the actual number — physically impossible to bypass.

---

### Loophole 10 — Out-of-Order Webhook Timestamps (Multi-Source Attribution)
**Problem:** Webhooks from Google Ads / Meta / Email arrive out of order due to network lag. `last_touch` event writes before intermediate-touch event, breaking attribution reports.
**Fix:** Do not rely on `created_at` (DB insertion time). The `lead_touchpoints` schema must enforce a mandatory `event_occurred_at` field extracted from the originating platform's payload. All reporting queries must sort by `ORDER BY event_occurred_at ASC`.

---

### Loophole 11 — Outbound Loop Trap (Over-Automation)
**Problem:** Lead replies → drip stops. Agent takes 3 days to follow up manually → lead goes cold in total silence.
**Fix:** When automation shuts off due to user response, place lead into `Pending_Manual_Action` state. If agent does not log a manual interaction within 4 hours → fire high-priority SLA alert to manager OR auto-re-route lead to next available active agent.

---

### Loophole 12 — Zombie Re-Assignment Loop (Long-Term Nurture)
**Problem:** Old lead clicks a link after 6 months → re-routed to original agent who is already at capacity with high-intent inbound leads → live SLA metrics hurt.
**Fix:** Add a Capacity Check Gate to the re-engagement routing engine. Before routing back to original agent, check their current active load. If over capacity → route re-engaged lead to a dedicated "Nurture/Retention" specialist team instead.

---

### Loophole 13 — Trash Lead Starvation Cycle (Data Quality at Scale)
**Problem:** System continuously deprioritises low-data-health leads → they accumulate indefinitely at the bottom of the queue → agents ignore them → paid marketing data wasted.
**Fix:** Automated Enrichment Queue. Any lead with `data_health_score < 40` → automatically routed to a background queue that pings enrichment APIs (Clearbit / ZoomInfo) or sent to a dedicated junior data-hygiene team. Lead only reaches primary sales routing engine after health score threshold is met.
