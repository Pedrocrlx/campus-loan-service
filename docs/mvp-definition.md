# MVP Definition

**Campus IT Loan System – Cloud Native DevOps**

Phase 2: MVP & Development

## 1. Journeys

| Journey | Description |
| --- | --- |
| **Browse** | Visitors and students can browse equipment and view related details. |
| **Reserve** | Students can reserve equipment. Only one student can reserve the last available unit. The loan period is calculated as two days. |
| **Collect** | Staff mark reserved equipment as collected and update its status. A confirmation email is added to a queue. |
| **Return** | Staff change the status of collected equipment to returned, making it available again. A confirmation email is added to the queue. |
| **Waitlist** | Students can join a device waitlist and receive an email when a unit becomes available. This does not guarantee a reservation. |
| **Authentication and RBAC** | Visitors can view public information. Students can reserve equipment and manage their own waitlists. Staff can record collections and returns. Backend APIs enforce these permissions. |

### MVP functionality

- Visitors can browse without signing in.
- Students can sign in, reserve equipment and see the reservation outcome.
- Only one reservation can succeed when two students request the last available unit.
- Staff can record collections and returns. Invalid status changes are not allowed.
- Returning equipment makes it available again and triggers the relevant emails.
- Users without the correct permissions cannot access protected features.
- The full process can be demonstrated on Azure using sample data.

### Additional functionality not currently in scope

- Multi-region disaster recovery and a third cloud environment.

## 2. Services and containers

All seven containers from the updated Phase 1 Container diagram are included in the MVP.

| Phase 1 container | MVP responsibility |
| --- | --- |
| **Web Application** | React/Vite frontend for browsing, sign-in, reservations and staff tasks. Deployed on Azure Container Apps. |
| **Catalog Service** | Python/FastAPI API that provides equipment models, categories and details. Deployed on Azure Container Apps. |
| **Catalog Data** | Device model information stored in Azure Cosmos DB for NoSQL. Only the Catalog Service accesses this database at runtime. |
| **Loan Service** | Python/FastAPI API that manages physical equipment, availability, reservations, collections, returns and waitlists. Deployed on Azure Container Apps. |
| **Loan Data** | Azure Database for PostgreSQL, accessed by the Loan Service. Transactions keep allocations and equipment statuses consistent. |
| **Notification Queue** | Azure Queue Storage keeps email processing separate from HTTP requests. |
| **Notification Function** | Azure Functions processes queued messages and sends emails using the Resend API. |

### Container development plan

All seven internal containers are essential to the MVP. The priority number shows the planned build order.

| Container | Priority | Security and access | Test mocks and integration |
| --- | --- | --- | --- |
| **Catalog Service** | P1 | Public, read-only HTTPS API. No Auth0 dependency. Managed identity for Cosmos DB. | Fake in-memory repository for unit tests. Integration tests for brand, model and category searches. |
| **Catalog Data** | P1 | Cosmos DB read-only data-plane RBAC for the running service. Separate identity for adding seed data. | Fake repository in unit tests; dedicated Cosmos DB test database for integration. |
| **Loan Service** | P2 | Availability is public. Protected features use JWT, student/staff RBAC, ownership checks and HTTPS. | Fake repository, mock Catalog API and mock queue publisher. Integration tests with real dependencies. |
| **Loan Data** | P2 | Managed identity and Microsoft Entra authentication, limited PostgreSQL permissions and TLS. | Fake repository in unit tests. Dedicated PostgreSQL database for transactions and concurrent reservation tests. |
| **Web Application** | P3 | Auth0 with OIDC/OAuth 2.0 and HTTPS. UI changes by role, while the backend checks actual permissions. | Mock Catalog and Loan API responses. Real API and end-to-end testing. |
| **Notification Queue** | P4 | Managed identities and Azure RBAC. Loan Service can send messages; Notification Function can process them. HTTPS. | Mock publisher in Loan Service unit tests. Dedicated queue or emulator for integration. |
| **Notification Function** | P4 | Managed identity to read the queue. Resend API key securely stored in Function App configuration. HTTPS. | Mock Resend API, including failures and retries. Test queue and controlled email integration. |

## 3. Development plan

Development is based on dependencies rather than fixed dates. Each milestone should deliver something that can be tested.

| Milestone | Tasks and success indicators |
| --- | --- |
| **M1 — Data and core services** | Create Cosmos DB and PostgreSQL structures. Build catalogue, availability, atomic reservations, collections and returns. Test APIs and databases. |
| **M2 — Authentication and authorisation** | Configure Auth0 and validate JWTs. Set student and staff roles and test protected operations and ownership checks. |
| **M3 — Frontend** | Connect catalogue, availability, sign-in, reservations and staff collection/return screens. Demonstrate the core process locally. |
| **M4 — Waitlist and notifications** | Complete waitlist logic, queue publishing and Notification Function. Test collection, return and availability emails, including failures and retries. |
| **M5 — Cloud and CI/CD** | Define Azure resources with Terraform. Use GitHub Actions for builds, tests and deployments. Set up secrets, HTTPS, service connections and basic monitoring. |
| **M6 — Sample data and final validation** | Add sample equipment and test accounts. Run end-to-end tests, demonstrate the application and update documentation and diagrams if needed. |

First, build Catalog Data and Catalog Service (P1), followed by Loan Data and Loan Service (P2). Configure Auth0 before connecting the frontend (P3). Then complete Notification Queue, Notification Function and Resend (P4). Waitlist rules belong to the Loan Service, while M4 finishes the email integration.

Azure access, identity and costs should be checked during M1. Automated tests should begin early and grow as the project develops.

## 4. Risks and dependencies

| Risk or dependency | Action |
| --- | --- |
| **Azure access and costs** | Check subscription permissions, regions and available resources early. Choose suitable configurations, monitor costs and use Terraform. |
| **Authentication (Auth0)** | Set up applications, API settings, roles and JWT claims. Validate issuer, audience, signature and expiry. Enforce RBAC in backend APIs. |
| **Secrets** | Never hard-code credentials. Use local environment variables during development and secure Azure/GitHub settings for deployment. Prefer managed identity and consider Key Vault if needed. |
| **Concurrent reservations** | Use PostgreSQL transactions, locking or atomic conditional updates. Test two students requesting the last unit. |
| **Service communication** | Set timeouts and return clear error responses. Do not confirm a reservation if validation or allocation fails. |
| **Notifications** | Process emails asynchronously, retry temporary failures and handle poison messages. Check Resend domain, API key and sending limits early. Consider duplicate emails and failures between saving database changes and publishing queue messages. An outbox may help if needed. |
| **Time limits** | Focus on the main loan process first. Keep the frontend simple and use sample inventory data. |
| **Cloud monitoring** | Check HTTPS, database connections and access rules. Use logs and Azure monitoring to investigate failures. Never log tokens or sensitive personal data. |

## 5. Phase 1 architecture

The current System Context, Container and Production Deployment diagrams remain the starting point for the MVP. All seven internal containers and the external systems are retained. No extra application containers are required.

### Changes from Phase 1

- A Production Deployment diagram was added to show how the containers map to Azure Container Apps, Cosmos DB, PostgreSQL Flexible Server, Storage Account and Function App.
- The Catalog Service only needs read access to Cosmos DB during normal operation. Seed data is added separately.
- The Catalog Service does not depend on Auth0 because its endpoints are public.
- Loan Service availability can be viewed without signing in. Other operations are protected by JWT and RBAC.
- Resend is the chosen email provider.

The updated Phase 2 diagram shows these changes. The diagrams describe the intended design and do not mean every resource has already been deployed.

## 6. Environments and CI/CD

| Environment | Description |
| --- | --- |
| **DEV** | Local development using Docker. |
| **QA** | Azure test environment, automatically deployed after a successful build and tests. |
| **PROD** | Azure production environment, deployed through an automated process after manual approval. |

GitHub Actions will handle building, testing and deployment. The validated build will move from QA to PROD after approval. Terraform will define cloud resources. Each Azure environment will have separate resources, settings, credentials and data. Only QA and PROD run on Azure. Check costs, permissions and manual approval support early.

## 7. Monitoring and resilience

- **Azure Monitor and Application Insights:** use logs and request/dependency information to investigate errors. Do not log tokens or personal data.
- **Health checks:** detect unhealthy Container Apps instances and support automatic recovery.
- **Timeouts:** stop services from waiting indefinitely. If validation or equipment allocation fails, the request should fail safely.
- **Email retries:** retry temporary failures and use poison-message handling when retries are exhausted. The main loan process should keep working if Resend is unavailable. Queue publishing failures and duplicate emails still need to be considered. An outbox is a possible solution, but it has not been confirmed.

### Success indicators

The MVP is complete when the full equipment loan process works on Azure, business and security tests pass, and notifications are processed asynchronously. QA must deploy automatically, while PROD deployment requires manual approval. Basic monitoring and recovery should be in place, the solution should follow the updated architecture, and the documentation should explain how to deploy it again.

![Development container diagram](assets/mvp-development-plan.png)
