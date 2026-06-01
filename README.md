# SignSetu Video Caption Processing API Test Automation Suite

This repository implements a resilient backend automation testing framework for the SignSetu Video Caption Processing Pipeline API.

## 🚀 Execution Strategy & Architecture

### 1. Repeatability & Isolation
To prevent the framework from falling into stale-state traps, the architecture utilizes a `function`-scoped pytest fixture (`created_video`) that implements the complete setup and teardown lifecycle. 
* Every test case requiring a data set automatically provisions its target environment.
* The test execution relies heavily on `try/finally` behavior abstracted via the python `yield` keyword to clean up resources after execution, ensuring the tests remain completely idempotent across subsequent runs.

### 2. Handling Asynchronous Operations
The caption generation service executes as an asynchronous background worker. To solve this without using arbitrary static sleep thresholds (which trigger brittle failures or unneeded latency), the framework features a **Dynamic Polling Loop Control Mechanism**:
* It requests resource states every 2 seconds up to a configurable max retry index (10 cycles).
* It breaks compilation immediately upon arriving at a terminal status (`completed` or `failed`), maximizing execution speed.

### 3. Depth of Data Validation
Rather than checking standard HTTP `200 OK` status codes alone, the suite deeply scrutinizes payload integrity structural bounds:
* Checks explicit schema structural elements (checking key presence matrices like `text` and child values).
* Evaluates non-emptiness validations on strings emitted by upstream microservices.

---

## 🔍 Caught Vulnerabilities & Edge Cases Matrix

Our suite actively attempts to break system assumptions via negative security patterns, identifying the following exposure planes:

| Vulnerability Type | Test Case Selector | Expected Risk Mitigation |
| :--- | :--- | :--- |
| **IDOR / Broken Object Level Authentication** | `test_idor_vulnerability_on_video_fetch` | Ensures cross-tenant isolation boundaries prevent external actors from intercepting direct resource pointers. |
| **Unauthorized Deletion Attacks** | `test_idor_vulnerability_on_video_deletion` | Ensures malicious actors cannot clear downstream DB states without checking authorization scopes. |
| **State-Machine Race Conditions** | `test_race_condition_on_duplicate_processing` | Floods concurrent API pipeline triggers to expose multi-threading lock exhaustion bugs (e.g., duplicate generation billing charges). |
| **Malformed Schemas** | `test_create_video_invalid_payload` | Validates database sanitation and schema defenses against payload injection. |

---

## 🛠️ Step-by-Step Local Setup

1. **Clone the repository** and navigate to your working directory.
2. **Install core testing dependancies**:
   ```bash
   pip install -r requirements.txt