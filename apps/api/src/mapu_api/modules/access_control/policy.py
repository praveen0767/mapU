from dataclasses import dataclass
from uuid import UUID

ROLE_ADMIN = "ADMIN"
ROLE_RESEARCHER = "RESEARCHER"
ROLE_CANDIDATE = "CANDIDATE"
ROLE_COORDINATOR = "COORDINATOR"
ROLE_FIELD_WORKER = "FIELD_WORKER"
ROLE_AUDITOR = "AUDITOR"

ALL_ROLES = (
    ROLE_ADMIN,
    ROLE_RESEARCHER,
    ROLE_CANDIDATE,
    ROLE_COORDINATOR,
    ROLE_FIELD_WORKER,
    ROLE_AUDITOR,
)

# Canonical permission vocabulary
PERM_USERS_MANAGE = "users:manage"
PERM_USERS_READ_METADATA = "users:read_metadata"
PERM_ROLES_MANAGE = "roles:manage"
PERM_GEOGRAPHY_MANAGE = "geography:manage"
PERM_GEOGRAPHY_READ = "geography:read"
PERM_REFERENCES_MANAGE = "references:manage"
PERM_REFERENCES_READ = "references:read"
PERM_ASSIGNMENTS_MANAGE = "assignments:manage"
PERM_ASSIGNMENTS_READ_OWN = "assignments:read_own"
PERM_SURVEYS_MANAGE = "surveys:manage"
PERM_SURVEYS_PUBLISH = "surveys:publish"
PERM_SURVEYS_READ = "surveys:read"
PERM_CONSENT_RECORD = "consent:record"
PERM_VISITS_WRITE_OWN = "visits:write_own"
PERM_SUBMISSIONS_READ_OWN = "submissions:read_own"
PERM_SUBMISSIONS_READ_METADATA = "submissions:read_metadata"
PERM_AUDIT_READ = "audit:read"
PERM_RESEARCH_SUMMARY_MANAGE = "research_summary:manage"
PERM_RESEARCH_SUMMARY_PUBLISH = "research_summary:publish"
PERM_RESEARCH_SUMMARY_READ_PUBLISHED = "research_summary:read_published"

PERMISSION_DESCRIPTIONS: dict[str, str] = {
    PERM_USERS_MANAGE: "Create, update, activate, and deactivate user accounts",
    PERM_USERS_READ_METADATA: "Read non-secret user account metadata",
    PERM_ROLES_MANAGE: "Assign and revoke user roles and geographic scopes",
    PERM_GEOGRAPHY_MANAGE: "Create and update constituencies and booths",
    PERM_GEOGRAPHY_READ: "Read authorised constituencies and booths",
    PERM_REFERENCES_MANAGE: "Generate and manage random household references",
    PERM_REFERENCES_READ: "Read authorised household references",
    PERM_ASSIGNMENTS_MANAGE: "Create, view, and reassign operational assignments within scope",
    PERM_ASSIGNMENTS_READ_OWN: "Read own assigned household references",
    PERM_SURVEYS_MANAGE: "Create, edit, validate, and clone questionnaire drafts",
    PERM_SURVEYS_PUBLISH: "Publish approved questionnaire versions",
    PERM_SURVEYS_READ: "Read published questionnaires",
    PERM_CONSENT_RECORD: "Record voluntary consent disposition for assigned references",
    PERM_VISITS_WRITE_OWN: "Create, save, resume, and submit own Visit 1 and Visit 2 records",
    PERM_SUBMISSIONS_READ_OWN: "Read own submission status and history",
    PERM_SUBMISSIONS_READ_METADATA: "Read scoped submission lifecycle metadata without raw answers",
    PERM_AUDIT_READ: "Read append-only audit event metadata",
    PERM_RESEARCH_SUMMARY_MANAGE: "Create, edit, and submit research summary drafts for review",
    PERM_RESEARCH_SUMMARY_PUBLISH: "Approve and publish research summaries",
    PERM_RESEARCH_SUMMARY_READ_PUBLISHED: "Read published research summaries within scope",
}

ROLE_PERMISSIONS: dict[str, tuple[str, ...]] = {
    ROLE_ADMIN: (
        PERM_USERS_MANAGE,
        PERM_USERS_READ_METADATA,
        PERM_ROLES_MANAGE,
        PERM_GEOGRAPHY_MANAGE,
        PERM_GEOGRAPHY_READ,
        PERM_REFERENCES_MANAGE,
        PERM_REFERENCES_READ,
        PERM_ASSIGNMENTS_MANAGE,
        PERM_SURVEYS_MANAGE,
        PERM_SURVEYS_PUBLISH,
        PERM_SURVEYS_READ,
        PERM_SUBMISSIONS_READ_METADATA,
        PERM_AUDIT_READ,
        PERM_RESEARCH_SUMMARY_MANAGE,
        PERM_RESEARCH_SUMMARY_PUBLISH,
        PERM_RESEARCH_SUMMARY_READ_PUBLISHED,
    ),
    ROLE_RESEARCHER: (
        PERM_GEOGRAPHY_READ,
        PERM_SURVEYS_MANAGE,
        PERM_SURVEYS_PUBLISH,
        PERM_SURVEYS_READ,
        PERM_RESEARCH_SUMMARY_MANAGE,
        PERM_RESEARCH_SUMMARY_READ_PUBLISHED,
    ),
    ROLE_CANDIDATE: (
        PERM_GEOGRAPHY_READ,
        PERM_RESEARCH_SUMMARY_READ_PUBLISHED,
    ),
    ROLE_COORDINATOR: (
        PERM_GEOGRAPHY_READ,
        PERM_REFERENCES_MANAGE,
        PERM_REFERENCES_READ,
        PERM_ASSIGNMENTS_MANAGE,
        PERM_SURVEYS_READ,
        PERM_SUBMISSIONS_READ_METADATA,
        PERM_USERS_READ_METADATA,
    ),
    ROLE_FIELD_WORKER: (
        PERM_GEOGRAPHY_READ,
        PERM_ASSIGNMENTS_READ_OWN,
        PERM_SURVEYS_READ,
        PERM_CONSENT_RECORD,
        PERM_VISITS_WRITE_OWN,
        PERM_SUBMISSIONS_READ_OWN,
    ),
    ROLE_AUDITOR: (
        PERM_AUDIT_READ,
        PERM_GEOGRAPHY_READ,
        PERM_USERS_READ_METADATA,
        PERM_SUBMISSIONS_READ_METADATA,
        PERM_SURVEYS_READ,
        PERM_RESEARCH_SUMMARY_READ_PUBLISHED,
    ),
}


@dataclass(frozen=True)
class ScopeGrant:
    constituency_id: UUID
    booth_id: UUID | None
