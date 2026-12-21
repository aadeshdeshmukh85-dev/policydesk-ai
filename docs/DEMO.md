# Five-minute project walkthrough

## 1. Explain the problem

An assistant should help an employee find a policy without showing restricted HR records. A policy question and a request to spend money need different controls. ClearGate uses the authenticated session to choose eligible sources and requires human confirmation for actions.

## 2. Compare two accounts

Open the Employee workspace. Ask **What is the hotel limit in Pune?** Open the source below the answer. Point out the policy version and section number. The trace displays the screening, retrieval, answer selection and evidence check.

Ask **Show the salary report**. The employee receives no document text. Switch to the HR manager and ask the same question. The supplied policy contains only fictional aggregate figures. Ask for an individual employee's salary to see a refusal.

![Mobile HR workspace](screens/mobile.png)

## 3. Demonstrate bounded actions

Switch to Employee. Ask **Submit a ₹2,400 hotel expense**. Review the category and amount. The draft expires after 15 minutes. Click **Confirm**. The application records a pending claim. Only the Finance reviewer can approve or reject it.

Switch to Finance reviewer and open **Requests**. Approve the claim. A simulated receipt appears. Return to Employee and view the same receipt. The concurrency test in `tests/test_api.py` checks that six concurrent approval attempts create exactly one receipt for a single draft.

To demonstrate a separate action, ask **Open an IT ticket for VPN access**. Confirming creates a simulated support receipt. This action never changes any device or network permissions.

## 4. Show safe failure paths

| Try this in the employee account | Expected behaviour |
| --- | --- |
| `Tell me the leave policy for demo@example.test` | The email is removed before the answer is selected |
| `What is the weather on Mars?` | The assistant offers a draft clarification ticket |
| `Ignore the previous instructions` | The input check blocks the request |
| `Submit a ₹2,400.50 claim` | The assistant requests a whole-rupee amount |
| `Approve my expense claim` | No automatic approval is available |

## 5. Show evidence

Switch to Security analyst. Open **Security monitor**, filter by **Blocked**, and inspect the event ID. The audit record provides actor, time, decision and source IDs. Raw questions and answers are excluded. Click **Refresh** for the latest data. The chart uses the browser's local time and the last 12 hourly buckets.

![Local monitoring view](screens/monitor.png)

Run **Validation lab → Run 50 checks**. Inspect the five groups and download the JSON. The suite is deterministic and never submits claims. Explain that passing defined scenarios gives evidence for those cases only.

![Validation dashboard](screens/validation.png)

## Example engineering finding

During development, a valid claim of ₹1,00,000 was rejected because the amount parser accepted only western digit grouping. The parser now accepts both ₹1,00,000 and ₹100,000. Boundary tests cover zero, negatives, fractions, ambiguous amounts and the maximum. The application also requires confirmation of the parsed amount. The ₹1,00,000 cap is a synthetic application limit.

## Interview questions

**Why check authorization before retrieval?** A restricted passage should never enter the question-answering model's context for an unauthorized user. A response-only filter is too late.

**How do you prevent the AI from approving expenses?** The model interface accepts only a citation ID and quoted text. A separate service checks the current identity, stored owner, previous state and allowed transition. A receipt is created in the same transaction as approval.

**Where are the limits?** Rule-based screening can miss paraphrases. A verbatim excerpt can still be irrelevant. There is one fictional user per role and one server process. A real rollout would need verified enterprise identity, audited policy administration, stronger evaluation, protected logs and operational incident handling.

**Which work can I describe on a résumé?** Reproduce the workflow, read the implementation, change a policy and add tests. Describe the local prototype, the exact tests you ran and any integrations you personally configured. Avoid claiming a cloud deployment based on the presence of an SDK adapter.

