# Deployment

The [public demo](https://ambern.dev/graphrag/) is one Uvicorn process behind Caddy on my own server. It reads the synthetic manuals into memory, answers only listed questions, limits requests per client address and uses no database.

The rest of this page is a plan for the full PostgreSQL version. It has not been deployed.

| Job | Google Cloud plan | AWS equivalent |
|---|---|---|
| Run the stateless API container | Cloud Run | ECS on Fargate behind an Application Load Balancer |
| Store documents, vectors, graph edges and reviews | Cloud SQL for PostgreSQL with pgvector | RDS for PostgreSQL with pgvector |
| Supply application credentials at runtime | Secret Manager with a service identity | Secrets Manager with a task role |

## Cost worksheet

Planning date: 28 December 2026. An estimate needs a region, runtime size, request volume, database uptime, storage, backups and outbound traffic. Include the load balancer for AWS and secret access on either platform. Rates and totals are unquoted. Record the pricing date, currency, assumptions and calculator estimate before choosing a host.

- Google Cloud pricing: [Cloud Run](https://cloud.google.com/run/pricing), [Cloud SQL](https://cloud.google.com/sql/pricing), [Secret Manager](https://cloud.google.com/secret-manager/pricing).
- AWS pricing: [Fargate](https://aws.amazon.com/fargate/pricing/), [load balancing](https://aws.amazon.com/elasticloadbalancing/pricing/), [RDS PostgreSQL](https://aws.amazon.com/rds/postgresql/pricing/), [Secrets Manager](https://aws.amazon.com/secrets-manager/pricing/).

## Before hosting

Confirm the managed PostgreSQL engine and extension versions in the chosen region. Replace the development database trust setting with private authenticated connections. Set access roles, rotation and audit policy, rehearse migration and restore, and cap service concurrency against the database connection budget. Measure end-to-end latency on the chosen configuration. Hosting requires a separate approval.
