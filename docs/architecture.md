# Return Shield — System Architecture Document

## Overview

**Return Shield** provides an AI-powered return and refund risk assessment engine designed to protect modern e-commerce ecosystems against policy abuse, wardrobing, false damage claims, and serial fraud.

This document details the core data flow, service boundaries, decision lifecycle, and future mobile/edge AI compatibility.

---

## 1. Primary Fraud Analysis Flow

The core system architecture connects customers, storefronts, the Return Shield risk engine, and merchant review interfaces:

```
+------------------+
| Customer Action  |  Customer discovers damaged/defective product or changes mind
+--------+---------+
         |
         v
+------------------+
|   E-Commerce     |  Collects order details, reason, and photo evidence;
|    Platform      |  Dispatches structured return request
+--------+---------+
         |
         v (HTTP / REST API with API-Key)
+----------------------------------+
|    Return Shield API (FastAPI)   |  Validates request payload, authenticates merchant key,
+----------------+-----------------+  persists return reference
                 |
                 v
+----------------------------------+
|        Fraud / Risk Engine       |  Combines multiple evaluation signals:
|                                  |  1. Policy Engine (Return window, returnable flags)
|                                  |  2. Customer Velocity (Return frequency, refund count)
|                                  |  3. Evidence Analysis (Image quality, photo metadata)
|                                  |  4. ML Scoring (Explainable model weights)
+----------------+-----------------+
                 |
                 v
+----------------------------------+
|           Risk Result            |  Produces deterministic & explainable output:
|                                  |  - Risk Score (0 - 100)
|                                  |  - Risk Tier (LOW / MEDIUM / HIGH)
|                                  |  - Explainable Drivers (Reasons list)
|                                  |  - Recommended Action (AUTO_APPROVE / MANUAL_REVIEW / REJECT)
+----------------+-----------------+
                 |
        +--------+--------+
        |                 |
        v                 v
+----------------+  +------------------------------------+
| Customer Alert |  | Merchant / Risk Review Dashboard  |
|                |  |                                    |
| Real-time claim|  | - Low Risk: Instant auto-refund    |
| status update: |  | - Med Risk: Queue for verification |
| "Under Review" |  | - High Risk: Deep-dive inspector   |
| or "Approved"  |  |   with evidence photo and reasons  |
+----------------+  +------------------------------------+
```

---

## 2. Decision Logic & Signal Synthesis

Return Shield **never** flags a customer as fraudulent based on an isolated signal. Instead, multiple independent vectors are synthesized:

```
                +---------------------------------+
                |   Product Returnability Policy  |
                +----------------+----------------+
                                 |
+----------------------------+   |   +----------------------------+
|   Customer Return Velocity |---+---|   Evidence Integrity       |
|   (Historical return rate) |   |   |   (Exif, blur, duplicates) |
+----------------------------+   |   +----------------------------+
                                 |
                +----------------+----------------+
                |    Claim Value Anomaly Matrix   |
                +----------------+----------------+
                                 |
                                 v
                +---------------------------------+
                |   Multi-Signal Risk Evaluator   |
                +----------------+----------------+
                                 |
               +-----------------+-----------------+
               |                                   |
        Score: 0 - 34                       Score: 35 - 69                      Score: 70 - 100
          Level: LOW                         Level: MEDIUM                         Level: HIGH
   Action: AUTO_APPROVE                  Action: MANUAL_REVIEW                 Action: MANUAL_REVIEW / REJECT
```

---

## 3. Future Mobile / Edge Intelligence Compatibility

Return Shield is explicitly designed to support future edge intelligence from mobile devices (such as iQOO devices) without altering the core API contracts:

```
+------------------------------------------+
|          iQOO / Android Device           |
+--------------------+---------------------+
                     |
                     v
+--------------------+---------------------+
|         High-Resolution Camera           |  Captures raw uncompressed frames of product
+--------------------+---------------------+
                     |
                     v
+--------------------+---------------------+
|          On-Device AI Engine             |  Runs lightweight ONNX Runtime model:
|          (Edge Processing)               |  - Real-time blur detection
|                                          |  - Lighting / glare verification
|                                          |  - Barcode / serial extraction
|                                          |  - Tamper & packaging authenticity
+--------------------+---------------------+
                     |
                     v
+--------------------+---------------------+
|         Evidence Feature Vector          |  Lightweight extracted features and verified
|                                          |  cryptographic image hashes
+--------------------+---------------------+
                     |
                     v (HTTPS POST /api/v1/evidence)
+------------------------------------------+
|            Return Shield API             |  Consumes feature vector alongside standard claim
+--------------------+---------------------+
                     |
                     v
+--------------------+---------------------+
|         Fraud / Risk Engine              |  Fuses edge features into overall risk assessment
+--------------------+---------------------+
                     |
                     v
+--------------------+---------------------+
|             Risk Score                   |  Accurate, instant evaluation
+------------------------------------------+
```

### Architectural Guarantees for Future Mobile Integration
1. **Separation of API & Presentation**: The Return Shield API is agnostic to the client origin (web storefront, mobile app, merchant ERP).
2. **Payload Extensibility**: The `EvidenceFile` schema includes a `meta_info` JSON column capable of ingesting arbitrary edge features (ONNX model outputs, confidence scores, camera sensor metadata).
3. **Stateless Security**: API-key and JWT tokens ensure mobile sessions authenticate securely using the exact same standard headers (`X-API-Key`, `Authorization: Bearer <token>`).
