# ReturnShield API Compatibility Inventory

**Inventory date:** 2026-12-01  
**Runtime prefix:** `settings.API_V1_PREFIX`, default `/api/v1`. The table below describes the active routers included by `backend/app/api/v1/api.py`, not the legacy routers or stale `api/openapi.yaml`.

## Active routes

| Method and path | Request | Response | Authentication / authorization | Compatibility notes |
|---|---|---|---|---|
| `GET /health` | None | JSON `{status, service}` | None | Root health check; verified HTTP 200 in the audit environment. |
| `GET /api/v1/health` | None | `HealthResponse` | None | Versioned health route. |
| `POST /api/v1/auth/register` | `UserCreate`: `email`, `password`, `full_name`, optional `role` | `UserRead`; HTTP 201 | None | **Security defect:** request currently accepts `customer`, `merchant`, or `admin`; planned change to customer-only public registration requires an API behavior change and regression tests. |
| `POST /api/v1/auth/login` | `LoginRequest`: `email`, `password` | `Token`: access token, token type, expiry | None | JWT role/subject claims originate from stored user record. |
| `GET /api/v1/auth/me` | None | `UserRead` | Bearer JWT | Returns authenticated user's profile. |
| `GET /api/v1/products` | None | `List[ProductRead]` | None | Product schema includes SKU, name, category, price, description, image, returnability, return window, stock, ID, and active flag. |
| `GET /api/v1/products/{product_id}` | Path `product_id` | `ProductRead` | None | 404 for missing product. |
| `POST /api/v1/orders` | `OrderCreate`: non-empty `items[]` with `product_id`, `quantity` | `OrderRead`; HTTP 201 | Bearer JWT | Creates for authenticated user. Current service sets status to `DELIVERED` immediately for demo testing. |
| `GET /api/v1/orders` | None | `List[OrderRead]` | Bearer JWT | Lists authenticated user's orders. |
| `GET /api/v1/orders/{order_id}` | Path `order_id` | `OrderRead` | Bearer JWT; merchant/admin can read all | Merchant access is global, not scoped to a merchant/store. |
| `POST /api/v1/returns` | `ReturnCreate`: `order_id`, `product_id`, `reason`, optional `reason_details` | `ReturnRead`; HTTP 201 | Bearer JWT | Validates ownership/policy, persists request, then attempts initial risk analysis. Risk errors are currently swallowed; response is customer-safe and omits internal assessment fields. |
| `GET /api/v1/returns` | None | `List[ReturnRead]` | Bearer JWT | Customers see own claims; merchant/admin see all claims. |
| `GET /api/v1/returns/{return_id}` | Path `return_id` | `ReturnRead` | Bearer JWT | Customers see own claim; merchant/admin can see any claim and merchant-only fields. |
| `PATCH /api/v1/returns/{return_id}/status` | `ReturnStatusUpdate`: optional free-form `status`, `refund_status` | `ReturnRead` | Bearer JWT; merchant/admin | **Compatibility/security concern:** directly mutates status/refund status without transition validation, formal decision row, or audit event. Preserve path only through a safe adapter if clients depend on it. |
| `POST /api/v1/returns/{return_id}/evidence` | Multipart `file` | `EvidenceFileRead`; HTTP 201 | Bearer JWT; customer owner or merchant/admin | Attempts image analysis and risk re-evaluation; failures currently swallowed. Upload limits/content validation are incomplete. |
| `POST /api/v1/returns/{return_id}/analyze-risk` | None | `RiskAssessmentResponse` | Bearer JWT; customer owner or merchant/admin | Persists combined rule/ML assessment and audit event. Numerical behavior is the existing contract. |
| `POST /api/v1/returns/{return_id}/approve` | `DecisionApproveRequest`: optional `merchant_note`, `refund_amount >= 0` | `ReturnRead` | Bearer JWT; merchant/admin | Uses transition validation, stores decision and audit event; human action. |
| `POST /api/v1/returns/{return_id}/reject` | `DecisionRejectRequest`: `reason`, optional `customer_message`, `internal_note` | `ReturnRead` | Bearer JWT; merchant/admin | Structured reason, customer-safe message, decision and audit event. |
| `POST /api/v1/returns/{return_id}/request-evidence` | `DecisionRequestEvidenceRequest`: `instructions` (min 5), optional `internal_note` | `ReturnRead` | Bearer JWT; merchant/admin | Persists customer message, decision, audit event. |
| `POST /api/v1/returns/{return_id}/escalate` | `DecisionEscalateRequest`: `reason`, optional `internal_note` | `ReturnRead` | Bearer JWT; merchant/admin | Structured escalation, decision and audit event. |
| `POST /api/v1/returns/{return_id}/notes` | `InternalNoteCreate`: `note` (min 1) | `InternalNoteResponse`; HTTP 201 | Bearer JWT; merchant/admin | Internal note and audit event. |
| `GET /api/v1/returns/{return_id}/decision-history` | Path `return_id` | `List[AuditLogEventResponse]` | Bearer JWT; merchant/admin | Returns chronological events. |
| `POST /api/v1/evidence/{evidence_id}/analyze` | Path `evidence_id` | `EvidenceAnalysisResponse` | Bearer JWT; merchant/admin | Executes and persists the current heuristic image pipeline. |
| `GET /api/v1/evidence/{evidence_id}/analysis` | Path `evidence_id` | `EvidenceAnalysisResponse` | Bearer JWT; merchant/admin | Runs analysis on demand if none exists. |
| `GET /api/v1/analytics/overview` | Query: `time_range`, optional `start_date`, `end_date` | `AnalyticsOverviewResponse` | Bearer JWT; merchant/admin | Global store data; not tenant-scoped. |
| `GET /api/v1/analytics/returns-trend` | Query: `time_range`, optional dates | `ReturnTrendResponse` | Bearer JWT; merchant/admin | Global store data; not tenant-scoped. |
| `GET /api/v1/analytics/risk-distribution` | Query: `time_range`, optional dates | `RiskDistributionResponse` | Bearer JWT; merchant/admin | Global store data; not tenant-scoped. |
| `GET /api/v1/analytics/return-reasons` | Query: `time_range`, optional dates | `ReturnReasonResponse` | Bearer JWT; merchant/admin | Global store data; not tenant-scoped. |
| `GET /api/v1/analytics/products` | Query: `time_range`, optional dates | `ProductRiskResponse` | Bearer JWT; merchant/admin | Global store data; not tenant-scoped. |
| `GET /api/v1/analytics/customers` | Query: `time_range`, optional dates, sort options | `CustomerRiskResponse` | Bearer JWT; merchant/admin | Global customer history; not tenant-scoped. |
| `GET /api/v1/analytics/evidence` | Query: `time_range`, optional dates | `EvidenceIntelligenceSummary` | Bearer JWT; merchant/admin | Global store data; not tenant-scoped. |
| `GET /api/v1/analytics/decisions` | Query: `time_range`, optional dates | `DecisionAnalyticsResponse` | Bearer JWT; merchant/admin | Global store data; not tenant-scoped. |
| `GET /api/v1/analytics/risk-vs-decision` | Query: `time_range`, optional dates | `RiskVsDecisionMatrix` | Bearer JWT; merchant/admin | Global store data; not tenant-scoped. |
| `GET /api/v1/analytics/financial` | Query: `time_range`, optional dates | `FinancialMetricsResponse` | Bearer JWT; merchant/admin | Global store data; not tenant-scoped. |
| `GET /api/v1/analytics/alerts` | None | `AttentionAlertsResponse` | Bearer JWT; merchant/admin | Global store data; not tenant-scoped. |
| `GET /api/v1/analytics/customers/{customer_id}` | Path `customer_id` | Customer profile/history payload | Bearer JWT; merchant/admin | Global store data; not tenant-scoped. |

## Common response and error behavior

- FastAPI validation errors are returned as HTTP 422 using the handler in `backend/app/main.py`.
- Unhandled exceptions are logged and returned as generic HTTP 500 by the global handler. Some evidence endpoint code currently creates a more detailed exception response; this should be normalized without altering success schemas.
- Return customers receive `ReturnRead` with risk assessment, decision, audit, internal notes, and evidence analysis omitted. Merchant/admin responses include those fields.
- Formal merchant actions record `MerchantDecision` and `ReturnDecisionEvent`; the generic status PATCH is an exception and currently bypasses both.

## Legacy/stale API documentation

- `api/openapi.yaml` contains only `POST /api/v1/risk/return-risk` with API-key authentication.
- A similarly named route exists in `backend/app/api/risk.py`, but it is not included in the active v1 router. Do not treat it as a supported active route.
- Legacy routers under `backend/app/api/` and SQLite CRUD helpers are not mounted by `backend/app/main.py`.

## Compatibility policy for planned work

1. Keep the existing route prefix, customer and merchant roles, return/order payloads, and risk response fields unless an explicit security fix requires a controlled change.
2. Preserve approve/reject/evidence-request/escalation and audit behavior as the canonical decision workflow.
3. For the generic status PATCH, retain the URL only if needed by existing clients; validate allowed state transitions and route consequential changes through the audited workflow.
4. Add investigation endpoints as separate routes with typed response schemas; do not repurpose the existing risk endpoint or alter its numerical scoring meaning.
5. Update OpenAPI from the active FastAPI app and test the published contract.
