# 20 — Hosting and budget approval

Pricing research checked 2026-12-19. AWS pages describe metered components and direct customers to the AWS Pricing Calculator; a region/configuration-specific quote has not been generated. Therefore no dollar amount is fabricated and **spending limit remains pending**.

| Environment/option | Components | Cost character / fit |
|---|---|---|
| Local development | Developer machine, Docker, local PostgreSQL, synthetic data | One-time developer hardware/licensing if needed; marginal compute mostly existing equipment; no cloud hosting. Keep away from real respondent data. |
| Staging | Small always-on or scheduled ECS/Fargate service, RDS PostgreSQL single-AZ, private S3, logs | Monthly fixed while running (DB and network endpoints), usage-variable compute/log/storage/requests; synthetic data. Can stop noncritical environments; preserve minimal restore proof. |
| Production candidate | ECS Fargate, RDS PostgreSQL, S3 private reports/backups, CloudWatch/OpenTelemetry, domain/DNS/TLS, network egress | Fixed baseline from always-on DB/compute and network; variable task vCPU/memory/runtime, storage, backups, requests, logs/egress. Multi-AZ adds resilience and cost. Quote before commitment. |
| Lower-ops alternative | Managed application platform + managed PostgreSQL from approved vendor | Simpler operations, vendor/region and data-processing review needed; compare support, backups, access controls and export capability. |
| Self-managed VM | Single VM + PostgreSQL + object backup | Lower apparent service bill but higher staffing, patching, failover, backup/restore and security risk; not preferred without operator capacity. |

AWS Mumbai (`ap-south-1`) is feasible only after service availability, counsel, latency, support and cost check. AWS pricing components: RDS instance-hours, storage, I/O/provisioned IOPS, backup snapshots and data transfer; Fargate requested vCPU/memory/storage runtime; S3 storage class, requests, retrieval, management and transfer; CloudWatch logs ingestion/storage/query, custom metrics/alarms; domain registration/renewal and DNS; data transfer/NAT endpoints and support plan. TLS certificates may have no direct ACM public certificate charge for supported integrations, but load balancers/data transfer still cost; confirm current terms. Logging volume and retention can dominate small deployments. DR copies/cross-region replication add storage and transfer and require legal review.

| Cost class | Include in quote |
|---|---|
| One-time setup | engineering/DevOps time, account/network/IAM, domain, migration rehearsal, security review |
| Monthly fixed | RDS baseline, minimum running tasks, load balancing/network endpoints, domain amortization, support plan |
| Variable | task runtime, requests/egress, storage growth, logs, exports, monitoring, backup retention |
| Backup/DR | snapshots, S3 copies, restore drills, optional second region/standby |
| Optional | WAF, enhanced monitoring, multi-AZ, centralized security logging, external penetration test |
| Scale | additional tasks, DB size/read replicas, higher availability, more retention/egress |

Assumptions for quote: one app/API, 48 booths, pilot cohort not yet known, low initial transaction volume, one production DB, synthetic staging, no high-volume public traffic. Obtain two calculator estimates (staging and prod), include taxes/currency exchange/egress/support, add approved contingency, set billing alerts. Budget Owner must specify monthly ceiling and one-time envelope before provisioning.

Official pricing references (checked 2026-12-19): [RDS PostgreSQL](https://aws.amazon.com/rds/postgresql/pricing/), [Fargate](https://aws.amazon.com/fargate/pricing/), [S3](https://aws.amazon.com/s3/pricing/), [CloudWatch](https://aws.amazon.com/cloudwatch/pricing/), [AWS Pricing Calculator](https://calculator.aws/). Prices vary by region, configuration and usage; these sources are not a quote.

Approval: Budget Owner __________ Date ________ Monthly limit ________ One-time limit ________ Selected option ________ Conditions ________
