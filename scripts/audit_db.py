"""Read-only PostgreSQL audit for mapU (no writes, no PII). Usage: see scripts/audit-db.ps1."""

import os

from sqlalchemy import create_engine, text

e = create_engine(os.environ["MAPU_DATABASE_URL"])


def q(sql: str):
    with e.connect() as c:
        return c.execute(text(sql)).fetchall()


print("ALEMBIC", q("select version_num from alembic_version"))
for t in [
    "constituencies", "booths", "constituency_elector_summaries", "election_events",
    "booth_election_results", "household_references", "assignments", "visits", "responses",
    "survey_versions", "consent_versions", "consent_dispositions", "ai_monthly_usage",
    "audit_events", "users", "user_roles", "user_geographic_scopes", "user_sessions",
]:
    print("COUNT", t, q(f"select count(*) from {t}")[0][0])
print("BOOTHS/CONST", q(
    "select c.code,c.name,count(b.id),count(b.source_reference) from constituencies c "
    "left join booths b on b.constituency_id=c.id group by 1,2"))
print("ELECTORS", q(
    "select c.code,roll_year,roll_type,total_electors,male_electors,female_electors,"
    "third_gender_electors,verification_status,publication_date,left(source_sha256,12) "
    "from constituency_elector_summaries s join constituencies c on c.id=s.constituency_id"))
print("EVENTS", q(
    "select c.code,election_year,total_electors,total_votes_polled from election_events e "
    "join constituencies c on c.id=e.constituency_id order by 2"))
print("SURVEYS", q("select code,version_number,status from survey_versions order by 1,2"))
print("USER STATUS", q("select status,count(*) from users group by 1"))
print("ROLE COUNTS", q("select role_code,count(*) from user_roles where revoked_at is null group by 1"))
print("SCOPES", q(
    "select c.code, count(*) filter (where booth_id is null), count(*) filter (where booth_id is not null) "
    "from user_geographic_scopes s join constituencies c on c.id=s.constituency_id group by 1"))
print("AUDIT ACTIONS", q("select action,count(*) from audit_events group by 1 order by 2 desc limit 15"))
print("REFS/ASSIGN", q("select status,count(*) from household_references group by 1"),
      q("select status,count(*) from assignments group by 1"))
print("INDEXES", [r[0] for r in q(
    "select indexname from pg_indexes where schemaname='public' and tablename in "
    "('booths','assignments','visits','household_references','audit_events',"
    "'constituency_elector_summaries')")])
print("BOOTH COLUMNS", [r[0] for r in q(
    "select column_name from information_schema.columns where table_name='booths' order by ordinal_position")])
print("CONST COLUMNS", [r[0] for r in q(
    "select column_name from information_schema.columns where table_name='constituencies' order by ordinal_position")])
