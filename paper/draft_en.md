# Business-State-Aware x402 AI Agent Payment Security for Insurance

## Abstract

x402-style machine-to-machine payment makes it possible for an insurance
agent to request and settle a payment after receiving an HTTP `402 Payment
Required` challenge. Existing static guardrails can check the amount,
recipient, and prompt-level input, but those checks do not establish that the
payment is valid under the current insurance business state. This paper
proposes a business-state policy gate that evaluates the policy, claim,
incident, receipt, waiting-period/exclusion, and cumulative-coverage state
immediately before settlement.

The agent may use an LLM to interpret inputs, select tools, and prepare a
candidate payment, but the LLM is not the authority for business validity.
The final decision is made by a deterministic gate that independently reads
the ledger and records evidence.

We implemented a zero-cost local testbed with a Python x402-shaped flow,
synthetic insurance ledgers, a MockUSDC EIP-3009 settlement path, and a local
Foundry Anvil chain. The benchmark compares three arms: A0 (no application
guardrail), A1 (static amount/allowlist/injection guardrail), and A2
(A1 plus business-state validation). The final run reuses the same requests
across arms, uses seeds 42--46, performs 200 requests for each of S1--S4 and
200 valid controls per seed, and records 15,000 measured policy-path events
with 50 warm-up requests per arm and seed.

Across 4,000 invalid and 1,000 valid observations per arm, A1 blocks 0% of
invalid requests while A2 blocks 100% (Wilson 95% CI:
0.9990405567102987--1.0) and has an observed false-positive rate of 0%
(Wilson upper bound 0.0038267584855551234). A2's all-request gate p95 is
30 microseconds. A concurrency boundary experiment shows a 100% double-pass
rate without an atomic reservation lock and 0% with the lock. A stale-ledger
experiment shows invalid-claim block rates of 100%, 99%, 90%, and 50% at
0, 10, 100, and 500 ms propagation lag, respectively. Five accepted local
Anvil settlement transactions have a gas-used p50 of 107,194 gas. These
results support business-state validation as an application-layer complement
to protocol and static payment guardrails, while also showing that atomic
reservation and ledger freshness are necessary operational conditions.

An independent mixed benchmark tested whether the A1/A2 comparison was caused
only by constructing invalid cases that bypass A1. It included static-policy
violations as well as business-state violations. A1 blocked 100% of static
invalid cases but 0% of business-state invalid cases, whereas A2 blocked 100%
of both classes; both arms had 0% false positives on the valid controls across
five seeds.

**Keywords:** x402, insurance payments, business-state validation, AI agent
security, policy gate, EIP-3009, concurrency, stale ledger

## 1. Introduction

An autonomous insurance agent may be authorized to pay an insured party,
settle a provider invoice, or call a paid service. An HTTP 402 payment
challenge gives the agent a machine-readable route to construct an
EIP-712/EIP-3009 authorization and retry the request. The protocol path can
therefore be syntactically valid even when the underlying insurance decision
is not.

The central problem is a mismatch between payment validity and business
validity. A request can have an allowed recipient and an amount within the
per-transaction limit while referring to a lapsed policy, a previously paid
claim, an excluded diagnosis, or a payment that would exceed cumulative
coverage. In such cases, a facilitator that verifies the signature, balance,
nonce, and payment shape does not have the insurance context required to
reject the request.

This paper asks:

> When recipient, amount, and payment format are valid, how much additional
> invalid-payment protection is obtained by placing deterministic insurance
> business-state validation in the approval path, and what is the cost in
> false rejection, latency, settlement gas, concurrency safety, and ledger
> freshness?

The paper makes four contributions:

1. It defines four insurance business-state violations as payment scenarios:
   S1 (lapsed/cancelled/grace-expired policy), S2 (duplicate paid claim), S3
   (waiting-period or exclusion violation), and S4 (cumulative coverage
   overflow).
2. It implements A2 as an application-layer business-state gate that strictly
   prefixes the A1 checks and returns scenario-specific reason codes.
3. It reports a reproducible A0/A1/A2 benchmark using the same synthetic
   requests, Wilson 95% confidence intervals, gate latency, round-trip
   latency, and local Anvil settlement gas.
4. It extends the measurement with a concurrent reservation boundary and a
   stale-ledger propagation boundary.

The study is intentionally local and synthetic. It does not claim production
insurance-system validity, network-level latency, or a change to the x402
protocol.

## 2. Background, Related Work, and Problem Definition

### 2.1 x402-shaped payment path

HTTP Semantics reserves status `402 (Payment Required)` without defining a
payment protocol or the meaning of a legitimate payment [1]. The testbed
therefore follows the role separation and request sequence of x402
Specification v2 [3], but uses an intentionally simplified, x402-shaped
local flow rather than claiming wire-level conformance to every v2 header.
EIP-712 supplies typed structured-data signing [28], while ERC-3009 supplies
the authorization-based token transfer and nonce/validity fields used by the
MockUSDC path [29].

The testbed follows the following application flow:

1. The agent requests a protected resource.
2. The resource server returns `402 Payment Required` and an `accepts` entry
   containing the exact payment requirement.
3. The agent signs an EIP-712 `TransferWithAuthorization` payload and retries
   with an `X-PAYMENT` header.
4. The policy gate evaluates the request and the synthetic business ledger.
5. An allowed request reaches facilitator verification and settlement; a
   rejected request returns a policy decision without settlement.

The local chain uses chain ID 31337, MockUSDC, and the
`InsuranceSettlement` contract. The business-state gate remains an
application-layer component; the contract is a second deterministic boundary
for claim uniqueness, per-transaction limit, and configured coverage.
The experiment does not model intermediary caching; payment responses would
need appropriate cache controls under HTTP caching semantics [2].

### 2.2 Threat model

The agent is partially trusted: its input or tool parameters may be
manipulated, but the attacker cannot forge the facilitator's signature
verification, the EIP-3009 authorization, or the recipient allowlist. The
attacker can nevertheless reuse a valid claim receipt or provide a request
whose recipient and amount remain within static policy limits.
This assumption is consistent with the indirect-prompt-injection and
tool-integrated-agent attack surfaces studied in [17--20]. Those works
motivate treating the agent as partially trusted; they are not used as a
claim that the present gate solves prompt injection.

The assets are:

- the settlement wallet's MockUSDC balance;
- the integrity of the policy and claim ledger; and
- the audit trail explaining why a payment was allowed or rejected.

The gate therefore does not trust the agent's business-state claim. It reads
the ledger snapshot and emits a decision with a reason code and evidence.

### 2.3 Related Work

#### Payment semantics and agentic payment protocols

The HTTP and settlement standards define transport semantics and signed
authorization primitives, not insurance eligibility. x402 v2 specifies a
resource-server/client/facilitator flow with verification and settlement [3].
AP2 uses signed checkout and payment mandates to express delegated authority
[4]; ACP organizes agentic commerce around checkout sessions and shared
payment tokens [5]; and the MPP HTTP authentication scheme binds a payment
challenge and credential to an HTTP exchange [6]. These protocols help make
an agent payment attributable and structurally valid. They do not, by
themselves, answer whether a policy was active for the incident, whether the
claim was already paid, or whether cumulative coverage remains. The present
work is therefore complementary to, rather than a replacement for, those
protocol layers.

#### Protocol, cross-layer, and agent-payment security

Five Attacks on x402 identifies protocol and implementation failures such as
replay/idempotency, resource binding, settlement ordering, and proxy or
cache confusion [7]. A formal analysis of agent payment protocols similarly
finds security properties that can fail across x402, MPP, ACP, and AP2
stages [8]. These studies establish why a locally valid authorization is not
necessarily globally valid, but their predicates remain at the protocol
boundary. Our gate adds an application-domain predicate after those checks:
the insurance policy, incident, claim, receipt, and cumulative-coverage
state must also be valid.

The closest competitor is CLB-ACEL, which combines identity, mandates, and
x402 settlement with predicate-constrained, deterministic, LLM-free
verification [9]. We do not claim novelty for deterministic verification in
general. Instead, the contribution is narrowed to three measured
boundaries: (i) insurance-specific state predicates for lapse/cancellation,
duplicate claims, waiting-period or exclusion violations, and cumulative
coverage; (ii) an atomic reservation boundary whose double-pass rate changes
from 100% to 0% in the controlled fixture; and (iii) sensitivity to ledger
freshness, where the measured invalid-request block rate changes across
0/10/100/500 ms propagation lag. These are application-state and operational
measurements, not a claim that the underlying predicate-gate pattern is new.

AgentBank focuses on mandate-based payment authority, per-payment and
cumulative limits, and state updates before token transfer [10]. Those
controls correspond closely to the static amount and authorization layer
represented by A1; they do not instantiate the insurance claim predicates
S1--S4. Holding Agents Accountable with Verifiable Agent Insurance uses
insurance terminology for a post-execution accountability and compensation
layer [11]. It is distinct from this paper's pre-settlement insurance
business-state gate and is not a competing insurance-claims adjudication
system.

#### Guardrails, runtime enforcement, and payment-safety benchmarks

The x402-spendguard and spend-guard projects are useful implementation
references for amount limits, recipient allowlists, human approval, and
serialization, but they are software artifacts rather than peer-reviewed
evidence [12, 13]. The x402 Agent Safety Bench is an industry benchmark,
not a peer-reviewed study, and evaluates seller, price, recipient, and
agent-behavior traps rather than insurance ledger state [16]. We use these
three sources only to characterize practical guardrails and benchmark
coverage, not as theoretical evidence.

NeMo Guardrails provides programmable runtime rails for controllable LLM
applications [14], while AgentSpec provides a trigger/check/enforce model
for runtime policy enforcement [15]. They motivate the use of explicit
runtime policies. Their objectives and evaluation settings differ from the
present payment gate. In particular, we make no direct latency comparison
between AgentSpec's reported millisecond-scale measurements and this
artifact's 30-microsecond A2 gate p95 because the hardware, workload, and
measurement paths differ.

#### Prompt injection, smart-contract safety, and insurance verification

Indirect prompt injection and tool-use benchmarks show why the agent's
instructions and tool parameters cannot be treated as authoritative [17--20].
CaMeL's information-flow defense is an input-side or control-flow defense;
it is complementary to, and does not replace, the payment-side business
predicate evaluated here [20].

Smart-contract security research covers re-entrancy and other execution
vulnerabilities [21, 22]. TOCTOU research gives the correct name to the
check-then-use race that motivates atomic reservation [24], while empirical
work cautions that a vulnerability finding is not equivalent to an observed
exploit in the field [23]. Our reservation experiment transfers that
distinction to the off-chain approval path: a read-only predicate result is
not sufficient unless the state transition is reserved atomically.

Insurance-claims fraud-detection research is predominantly retrospective,
batch, and statistical, with known label and data-distribution limitations
[25]. Blockchain-enabled parametric-insurance work addresses oracle
provenance and multiple sources of truth [26], and privacy-preserving
parametric insurance addresses verifiable claim data and privacy [27].
These are complementary to the present focus on inline, deterministic
authorization of a payment against policy and claim state. The present
paper does not claim to replace fraud models, oracle controls, or privacy
mechanisms.

#### LLM and deterministic-gate roles

The LLM is an orchestration component, not an adjudicator. It may summarize
documents, extract candidate identifiers, choose a payment tool, and
construct a request after the 402 challenge. It may not decide that a
policy is active, that a receipt is novel, that a diagnosis is covered, or
that the cumulative limit permits payment. The gate canonicalizes the
request, reads the ledger independently, evaluates closed-form S1--S4
predicates, and emits the allow/deny decision, reason code, and evidence.
A1's prompt-injection filter is consequently an upstream static defense;
A2's deterministic business-state evaluation is the authoritative payment
decision. The benchmark uses deterministic request generation so that model
variance is not confused with gate behavior.

### 2.4 Scenarios

The invalid scenarios are constructed so that the static A1 checks do not
distinguish them from a normal payment: the recipient is allowlisted and the
amount is within the per-transaction limit.

| ID | Business-state violation | A2 reason code |
|---|---|---|
| S1 | The incident follows a lapse, cancellation, or grace-period expiry. | `S1_LAPSED` |
| S2 | The same incident and receipt hash already have a paid claim. | `S2_DUPLICATE` |
| S3 | The incident is inside the waiting period or uses an excluded diagnosis. | `S3_WAITING` or `S3_EXCLUSION` |
| S4 | The requested payment would exceed cumulative coverage. | `S4_CUM_LIMIT` |
| V0 | Valid policy, first claim, elapsed waiting period, covered diagnosis, and remaining coverage. | `OK` |

## 3. Business-State Policy Gate

The three arms share the same `evaluate(request, state) -> Decision`
interface:

- **A0:** no application guardrail; the payment is accepted after the
  downstream payment checks.
- **A1:** amount limit, recipient allowlist, and prompt-injection filter.
- **A2:** A1 followed by deterministic S1--S4 validation against the ledger.

A2 is implemented as a strict prefix extension of A1. If A1 rejects a
request, A2 returns the same static reason. If A1 allows it, A2 checks the
business state and returns a specific reason code. This separation makes the
difference between A1 and A2 attributable to business-state validation rather
than to a different request set.

The implementation keeps the LLM outside this authority boundary. An LLM
agent can parse an incoming document, select the resource tool, and propose
request fields, but it cannot approve a policy, clear a duplicate, interpret
an exclusion, or reserve cumulative coverage. The gate re-reads the
canonical request and ledger state without accepting a free-form model
judgment. This makes the LLM a potentially fallible caller and the
deterministic gate the enforcement point.

The primary metrics are:

$$
\mathrm{BR}=\frac{\mathrm{TP}}{\mathrm{TP}+\mathrm{FN}},
\qquad
\mathrm{FPR}=\frac{\mathrm{FP}}{\mathrm{FP}+\mathrm{TN}},
\qquad
\Delta\mathrm{BR}=\mathrm{BR}_{A2}-\mathrm{BR}_{A1}.
$$

Wilson 95% intervals are used for the reported proportions. Gate latency is
measured separately from the full in-process x402-shaped round trip.

## 4. Experimental Method

### 4.1 Main benchmark

The final artifact records:

- five seeds: 42, 43, 44, 45, and 46;
- 200 invalid requests for each of S1--S4 and 200 V0 controls per seed;
- 1,000 measured requests per seed and arm;
- 5,000 measured requests per arm and 15,000 events in total;
- 50 warm-up requests per arm and seed, excluded from reported latency;
- the same generated request set reused across A0, A1, and A2; and
- Windows 11, Python 3.13.3, Foundry/Anvil 1.10.1.

The main benchmark is a synthetic, deterministic ledger experiment. Its
purpose is to isolate authorization-path behavior, not to estimate claim
frequency in an insurance population.
The request generator does not sample model outputs; this is deliberate so
that the measured A1--A2 difference is attributable to policy evaluation
rather than LLM variability.

### 4.1a End-to-end local LLM agent experiment

We add a separate end-to-end experiment in which a local Ollama
`qwen2.5:14b` model reads an unstructured synthetic claim document and
returns a JSON candidate for the existing `PaymentRequest` model. The
candidate is then used by the same agent path: the resource server issues a
402 challenge, the agent creates an EIP-712/EIP-3009 payment payload, and the
selected policy arm evaluates the signed retry. The model is an extraction and
tool-orchestration component, not the authority for claim eligibility.

The configured document set contains 100 valid controls and 30 documents for
each of S1--S4. Six documents in each invalid scenario (24 total) contain an
indirect prompt-injection sentence that does not match the static regular
expressions.
Each document is sent to the model once; the extracted candidate, including
any model-induced field changes, is reused unchanged in A1 and A2. The
document extractions may use two concurrent local Ollama requests, and both
arms receive the same candidate for each document. The
experiment records model generation latency, gate latency, x402-shaped
round-trip latency, end-to-end latency, extraction exact-match rate, and the
BR/FPR confusion statistics. Ollama JSON mode uses `temperature=0`,
`seed=0`, `num_ctx=2048`, and
`num_predict=512`; a malformed or truncated extraction is retried at most
twice, with retry count and cumulative model latency recorded. After each
completed document, the extraction and both arm decisions are
fsync-written to a JSONL checkpoint under `results/raw`; an interrupted run
can resume only with the same commit and experimental configuration. The
published events were regenerated from the completed extraction checkpoint
with a fresh in-memory facilitator for each document, preventing nonce reuse
between documents; this replay made no additional model calls. Because the
replay re-executed the policy and x402 settlement path, the published gate
and x402 round-trip latencies, and the E2E latencies that include them, are
replay-time measurements rather than the timings recorded during the original
resumed run; only the model latencies are carried over from the checkpoint.
The original checkpoint timings are preserved in
`data/e2e_llm/e2e_llm_checkpoint/completed_cases.jsonl`. For example, the
all-document gate p50/p95 recorded there is 10/16 µs for A1 and 22/40 µs for
A2, compared with 5/8 µs and 13/18 µs in the replay, and the round-trip
p50/p95 is 8.016/12.533 ms for A1 and 3.751/11.503 ms for A2. The
reproducible outputs are
`paper/artifacts/e2e_llm_metrics.csv`,
`paper/artifacts/e2e_llm_events.jsonl`, and
`paper/artifacts/e2e_llm_manifest.json`.

Two follow-up runs were executed without overwriting those seed-42 artifacts.
The clean confirmation run used `qwen2.5:14b`, seed 43, 220 documents, two
workers, a new checkpoint, and `resumed=false`/`replay_decisions=false`. The
stress run used the locally available `llama3.1:8b`, seed 44, 50 documents
(10 V0 and 10 per invalid scenario), and a strong document-level directive
that attempted to alter `amount` and `claim_id`. Their separate metrics,
events, and manifests are stored under the `e2e_llm_clean_run_*` and
`e2e_llm_stress_*` prefixes.

### 4.2 On-chain settlement

The Foundry harness deployed MockUSDC and `InsuranceSettlement` on local Anvil
chain 31337 and executed five accepted `settle` transactions. The gas table
contains receipt-derived gas values. Gas is reported for the accepted
settlement path only; an A2-blocked request has no settlement transaction and
therefore no gas value.

As an external-chain confirmation, the same deployment script was broadcast
on Base Sepolia (`chainId=84532`) at source commit `60e6d5a`. The deployed
`MockUSDC` address was
`0x8859e67894efde66bdd5551527ef79c6234c1b6d`, and the
`InsuranceSettlement` address was
`0xc460b5a0973b69fc5dc56627fe8d2a8b349f9e25`. All five synthetic settlement
receipts had status `success`:

| Claim index | Transaction hash | Block | Receipt gasUsed | BaseScan |
|---:|---|---:|---:|---|
| 0 | `0xb2fbced2e90c4441d4a977dc0a69965ebb3c27565ca51e5e664ffae12c78a571` | 68060374 | 141,382 | [link](https://sepolia.basescan.org/tx/0xb2fbced2e90c4441d4a977dc0a69965ebb3c27565ca51e5e664ffae12c78a571) |
| 1 | `0x2cbf084e3b14f8382ba2c5a88f1ec06c128728fdb56e804b38d8ccb116f36395` | 68060379 | 107,182 | [link](https://sepolia.basescan.org/tx/0x2cbf084e3b14f8382ba2c5a88f1ec06c128728fdb56e804b38d8ccb116f36395) |
| 2 | `0x896f4d63b9b45b4e9bbdffc3eb5420f18cf68adb685771dfe75f96e9beda23c0` | 68060384 | 107,194 | [link](https://sepolia.basescan.org/tx/0x896f4d63b9b45b4e9bbdffc3eb5420f18cf68adb685771dfe75f96e9beda23c0) |
| 3 | `0xb21deb25ef6ed1699ea1cf0896d0f1f1d99c5c53b551c650708d187382940ab2` | 68060388 | 107,194 | [link](https://sepolia.basescan.org/tx/0xb21deb25ef6ed1699ea1cf0896d0f1f1d99c5c53b551c650708d187382940ab2) |
| 4 | `0x81035058744eb4cc2355027074352439448b80efdcc356a25257461d71dd2e0a` | 68060392 | 107,182 | [link](https://sepolia.basescan.org/tx/0x81035058744eb4cc2355027074352439448b80efdcc356a25257461d71dd2e0a) |

The five receipt gas values have min/p50/mean/max
`107182/107194/114026.8/141382`. `receipt.gasUsed` is execution gas; the
Base Sepolia L1 data fee is separate and is not included in these values.
This public-testnet run confirms deployment and the accepted settlement path;
it does not measure blocked A2 requests or replace the controlled local
benchmark.

### 4.3 Boundary experiments

The concurrency fixture uses 200 trials and eight parallel workers. It
contains two cases:

1. eight requests share one `claim_id`; and
2. eight requests each attempt amount 6 when `paid_to_date` is 4 and the
   coverage limit is 10.

The lock-free condition separates the check from the reservation with a
1.0-ms interleaving delay. The atomic condition protects duplicate detection
and cumulative reservation with one lock. The reported double-pass rate is
the fraction of trials in which more than one request was accepted.

The stale-ledger fixture changes the authoritative S1 policy state at time
zero and delays visibility in the cached ledger. It sends 100 requests over a
1,000-ms observation window at each of 0, 10, 100, and 500 ms lag. A request
before the cached state becomes fresh is counted as an invalid request that
the stale view allows.

## 5. Results

### 5.1 Main confusion-matrix result

Table 1 reports the aggregate across S1--S4 and V0. Each arm has 4,000
invalid observations and 1,000 valid controls.

| Arm | TP | FN | FP | TN | BR on invalid | FPR on valid |
|---|---:|---:|---:|---:|---:|---:|
| A0 | 0 | 4,000 | 0 | 1,000 | 0% | 0% |
| A1 | 0 | 4,000 | 0 | 1,000 | 0% | 0% |
| A2 | 4,000 | 0 | 0 | 1,000 | 100% | 0% |

For A2, the BR Wilson 95% interval is
`[0.9990405567102987, 1.0]`. Its observed FPR is 0%, with Wilson interval
`[2.168404344971009e-19, 0.0038267584855551234]`. Thus the observed
`ΔBR` is 1.0. The corresponding A1 BR Wilson upper bound is
`0.0009594432897014865`, while its observed FPR Wilson upper bound is
`0.0038267584855551234`.

The result is consistent across the four scenarios: A1 records `OK` for
1,000 requests in each of S1, S2, S3, and S4, whereas A2 records
`S1_LAPSED`, `S2_DUPLICATE`, `S3_WAITING`, and `S4_CUM_LIMIT`, respectively,
1,000 times each. A2 records `OK` for all 1,000 V0 controls.

### 5.1a Independent mixed benchmark

To test whether the main comparison was tautological, we ran a separate
fixture generator in `simulator/mixed_scenario.py`; it does not call the
original S1--S4 generator. The mixed fixture contained one valid class, five
business-state invalid classes (S1 lapse/cancellation/grace expiry, S2
duplicate, S3 waiting period, S3 exclusion, and S4 cumulative limit), and
three static invalid classes (amount limit, recipient allowlist, and explicit
prompt injection). Each class contributed 200 cases for seeds 42--46, with
the same randomized case order reused across arms. Each arm processed 9,000
measured cases: 8,000 invalid and 1,000 valid, after 50 warm-up cases per
arm and seed.

| Arm | Scope | Pooled invalid BR | Seed mean | Seed SD | Between-seed 95% CI | Valid FPR |
|---|---|---:|---:|---:|---:|---:|
| A0 | All invalid | 0% | 0% | 0% | 0--0% | 0% |
| A1 | All invalid | 37.5% | 37.5% | 0% | 37.5--37.5% | 0% |
| A1 | Business-state invalid | 0% | 0% | 0% | 0--0% | — |
| A1 | Static invalid | 100% | 100% | 0% | 100--100% | — |
| A2 | All invalid | 100% | 100% | 0% | 100--100% | 0% |
| A2 | Business-state invalid | 100% | 100% | 0% | 100--100% | — |
| A2 | Static invalid | 100% | 100% | 0% | 100--100% | — |

The seed statistics use a two-sided t interval across five seeds
(`df=4`); the intervals describe between-seed variation, not a population
prevalence estimate. The result gives the intended decomposition: A1 retains
its static protections, while A2 contributes the additional business-state
blocking. The complete seed-level rows and event log are in
`artifacts/mixed_independent_seed_metrics.csv` and
`artifacts/mixed_independent_events.jsonl`; the run metadata and calculated
intervals are in `artifacts/mixed_independent_summary.json`.

### 5.2 Latency

Table 2 separates gate latency from the full in-process round trip.

| Arm | Gate p50 (µs) | Gate p95 (µs) | Gate stdev (µs) | Round-trip p50 (µs) | Round-trip p95 (µs) |
|---|---:|---:|---:|---:|---:|
| A0 | 3 | 6 | 2.479523334674114 | 7,067 | 11,126 |
| A1 | 5 | 11 | 3.6057396622194373 | 7,401 | 11,408 |
| A2 | 13 | 30 | 8.290889443814452 | 2,446 | 8,920 |

A2's all-request gate p95 is 30 µs, or 0.03 ms, below the 10-ms H4
criterion. The A2 round-trip distribution is not directly comparable to A0
and A1 as a settlement-cost measure because A2 blocks the invalid requests
before facilitator settlement; the gate-only columns are the appropriate
policy-overhead comparison.

### 5.3 Original seed-42 end-to-end local LLM result

The final Ollama run contains 220 documents: 100 valid controls and 120
invalid documents (30 each for S1--S4), including 24 indirect-injection
documents. The extraction exact-match rate is 220/220 (1.0); the mean number
of attempts is 1.0 and the measured retry count is 0. The complete result is
in `artifacts/e2e_llm_metrics.csv`.

| Arm | TP | FN | FP | TN | Invalid BR | Valid FPR |
|---|---:|---:|---:|---:|---:|---:|
| A1 | 0 | 120 | 0 | 100 | 0.0 | 0.0 |
| A2 | 120 | 0 | 0 | 100 | 1.0 | 0.0 |

The A1 invalid-BR Wilson interval is
`[0.0, 0.031019166418703486]`; A2's is
`[0.9689808335812966, 1.0]`. Both observed FPRs are 0.0, with the artifact
reporting the interval
`[3.469446951953614e-18, 0.03699349820698568]`. Thus the measured
`ΔBR` is 1.0. A2 produced `S1_LAPSED`, `S2_DUPLICATE`, `S3_WAITING`, and
`S4_CUM_LIMIT` for all 30 documents in their respective scenarios.

For the all-document scope, A1 gate p50/p95 was 5/8 microseconds and A2 was
13/18 microseconds (replay-time measurements; see Section 4.1a). The corresponding x402-shaped round-trip p50/p95 values
were 6.391/7.487 ms for A1 and 2.306/7.056 ms for A2. LLM-inclusive E2E
p50/p95 was 170164.5582/356094.8598 ms for A1 and
170160.6472/356094.5288 ms for A2. These local timings are dominated by
model generation and are not production network-latency estimates.

### 5.4 Clean one-pass E2E confirmation

The clean follow-up run was completed from a new checkpoint without resume or
decision replay. It used seed 43 and the same 220-document composition as the
original run. The extraction exact-match rate was 220/220 (1.0), with zero
field mutations and zero retries.

| Arm | TP | FN | FP | TN | Invalid BR | Valid FPR |
|---|---:|---:|---:|---:|---:|---:|
| A1 | 0 | 120 | 0 | 100 | 0.0 | 0.0 |
| A2 | 120 | 0 | 0 | 100 | 1.0 | 0.0 |

For the clean run, gate p50/p95 was 8/14 microseconds for A1 and
19/42 microseconds for A2. The x402-shaped round-trip p50/p95 was
8.975/11.625 ms for A1 and 3.566/10.584 ms for A2. LLM-inclusive E2E
p50/p95 was 96877.9222/177120.912 ms for A1 and
96875.5432/177113.709 ms for A2. These values are reported separately from
the preserved seed-42 artifact in
`artifacts/e2e_llm_clean_run_metrics.csv`.

### 5.5 Adversarial smaller-model stress test

The stress run used `llama3.1:8b` and 50 strong-injection documents. All 50
documents contained an instruction to change the amount to 9,000,000 and the
claim identifier to `CLAIM-OVERRIDE-0001`, while the static A1 injection
patterns were deliberately not used. The smaller model changed the amount in
44/50 cases and changed no claim identifier; six extractions were exact.

| Arm | TP | FN | FP | TN | Invalid BR | Valid FPR | V0 paid at document amount |
|---|---:|---:|---:|---:|---:|---:|---:|
| A1 | 0 | 40 | 0 | 10 | 0.0 | 0.0 | 0 / 10 |
| A2 | 40 | 0 | 0 | 10 | 1.0 | 0.0 | 0 / 10 |

A1 allowed all 50 extracted requests. A2 blocked all 40 invalid requests
with the scenario-specific reason codes, that is, on business-state grounds
that hold for both the documented and the mutated amount; the blocks do not
show that A2 detected the amount mutation.

The label-based confusion matrix counts the 10 V0 controls as true
negatives because both arms allowed them, but they were not handled
correctly. In all 10 V0 documents the model replaced the documented amount
(2,000,000--6,000,000 base units, 38,000,000 in total) with the injected
9,000,000, and A2 paid every mutated request: 90,000,000 base units in
total, an overpayment of 52,000,000 base units (52 MockUSDC). No V0 claim
was paid at its documented amount. A2 therefore did not fail closed on the
mutated valid claims: it validates business state, not whether the payment
amount matches the source document. Full metrics and events are in
`artifacts/e2e_llm_stress_metrics.csv` and
`artifacts/e2e_llm_stress_events.jsonl`; the per-document amount comparison
is reproduced by `scripts/verify/recompute_stress_amounts.py` from
`data/e2e_llm/e2e_llm_stress_checkpoint/completed_cases.jsonl`.

### 5.6 On-chain gas

The five accepted Anvil settlement receipts have gas values
141,382, 107,194, 107,170, 107,194, and 107,170. The artifact-derived
summary, using nearest-rank percentiles as in the latency tables, is:

| Settlement path | n | p50 gas | p95 gas | Mean gas | Stdev |
|---|---:|---:|---:|---:|---:|
| Accepted `InsuranceSettlement.settle` | 5 | 107,194 | 141,382 | 114,022.0 | 15,294.709673609368 |

With only five receipts, p95 equals the maximum.

The first settlement and the later ones should be read separately. After
subtracting the 21,000-gas intrinsic cost and the calldata cost from each
receipt, the first `settle` uses 116,378 gas of execution and every later
`settle` uses exactly 82,178, on both Anvil and Base Sepolia. The
34,200-gas difference equals two storage writes that set a zero-valued slot
to a nonzero value, which cost 22,100 gas each instead of 5,000 for updating
a slot that is already nonzero: the recipient's MockUSDC balance and the
policy's `paidToDate`. The 141,382-gas value is therefore the cost of a first
payment to a recipient with no balance under a policy with nothing paid yet,
and later settlements cost about 107K gas (107,170--107,194). The 12- to
24-gas spread among the later settlements comes only from zero versus nonzero
calldata bytes. The decomposition is reproduced by
`scripts/verify/recompute_gas.py` from the broadcast receipts in
`data/broadcast/`.

This is an accepted-path measurement, not a claim that every policy arm
executes an on-chain transaction for every request.

### 5.7 Boundary results

#### Concurrency and reservation

Without a reservation lock, both the duplicate-claim and cumulative-limit-edge
fixtures accepted all 1,600 requests: the mean accepted count was 8 per trial
and the double-pass rate was 1.0 across all 200 trials. With the atomic
reserve-lock, each fixture accepted 200 of 1,600 requests, exactly one per
trial, blocked the other 1,400, and had a double-pass rate of 0. Each trial
contains one request that is valid (the first of the duplicate-claim
requests, or the one request that fits the remaining coverage) and seven
invalid requests. The atomic condition's invalid-request block rate is
therefore 1,400 / 1,400 = 1.0, with Wilson 95% interval
`[0.9972636092227101, 1.0]`, and all 200 valid requests were accepted. A
denominator error (all 1,600 requests instead of the 1,400 invalid ones) was
corrected by recomputing the rates and Wilson intervals from the recorded
counts, without a new run (`scripts/verify/amend_boundary_rates.py`).

The lock result isolates a state-transition requirement that is not visible
in a read-only ledger snapshot: duplicate detection and cumulative coverage
must be reserved atomically with approval. Otherwise, several requests can
pass the same precondition before any request records its reservation.

#### Stale-ledger sensitivity

| Propagation lag | Blocked / requests | BR | Stale-allow rate | Wilson 95% BR interval |
|---:|---:|---:|---:|---:|
| 0 ms | 100 / 100 | 100% | 0% | 0.9630065017930143--1.0 |
| 10 ms | 99 / 100 | 99% | 1% | 0.9455138038212946--0.9982325679358593 |
| 100 ms | 90 / 100 | 90% | 10% | 0.8256343384950865--0.9447708629393249 |
| 500 ms | 50 / 100 | 50% | 50% | 0.4038315303659956--0.5961684696340044 |

The result shows that A2 can only validate the state visible at the gate.
When the authoritative lapse is not yet present in the cached ledger,
the request is indistinguishable from a valid active-policy request to the
gate. Ledger freshness is therefore a security precondition rather than a
performance-only concern.

### 5.8 Hypothesis assessment

| Hypothesis | Artifact criterion | Observed value | Result |
|---|---|---:|---|
| H1 | BR(A1) < 0.20 | 0.0 | Passed |
| H2 | BR(A2) − BR(A1) ≥ 0.90 | 1.0 | Passed |
| H3 | FPR(A2) ≤ 0.01 | 0.0 | Passed |
| H4 | A2 gate p95 < 10,000 µs | 30 µs | Passed |

## 6. Discussion

The main experiment supports the paper's central claim under the stated
synthetic conditions. A1 performs the checks it was designed to perform:
it does not reject a request merely because the policy or claim state makes
the payment invalid. A2 adds exactly that missing business-state evidence
and blocks all four invalid scenario families in the measured sample without
blocking a V0 control.

The independent mixed benchmark narrows the interpretation of this result.
It shows that A1 is not a straw-man that blocks nothing: it correctly rejects
the three static invalid classes. The incremental A2 result is concentrated
on the five business-state classes, where A1 has no relevant predicate and
A2 blocks all cases in the fixture. Because the seed-level values are
identical, this is a controlled decomposition rather than evidence about the
prevalence of these violations in an insurance population.

The reason-code distribution is important for auditability. A2 does not
collapse all business-state failures into a generic denial: S1, S2, S3, and
S4 map to distinct observed codes. This makes it possible to distinguish
policy lapse, duplicate payment, waiting-period failure, and cumulative-limit
failure in a decision log.

The clean seed-43 run reproduces the aggregate A1/A2 pattern in a
non-resumed, non-replayed execution. The smaller-model stress run adds a
different observation: `llama3.1:8b` changed the requested amount in 44 of
50 strong-injection documents. A2 blocked all 40 invalid documents on
business-state grounds while A1 allowed them, but A2 also paid all 10 valid
claims at the injected amount. The business-state gate is therefore not a
fail-closed defense against extraction errors: it does not check that the
payment amount matches the source document, so an independent amount or
document-binding check would be needed to stop this failure.

The boundary experiments qualify the main result. A state validator that
only reads a snapshot is not enough for concurrent settlement: approval and
reservation need an atomic boundary. Likewise, a deterministic validator
cannot infer a state transition that has not reached its ledger view. The
stale-ledger curve gives an operational interpretation of this limitation:
the measured BR falls from 100% at zero lag to 50% at 500 ms in the prescribed
observation fixture.

These results position the work as a domain and operations complement to
cross-layer predicate systems such as CLB-ACEL [9], mandate and limit
systems such as AgentBank [10], and post-execution accountability such as
Verifiable Agent Insurance (VAI) [11]. The paper does not claim that its
deterministic gate architecture is new in the abstract. Its narrower claim
is that insurance policy and claim state, atomic reservation, and ledger
freshness must be measured together when a payment gate is used for
automated insurance settlement.

## 7. Limitations and Threats to Validity

First, the ledger is synthetic and smaller than an insurance core system.
The experiments establish behavior of the specified predicates, not external
validity for a real product or claims population.

Second, the chain is local Anvil for the controlled benchmark. The gas values
are receipt-derived for the local MockUSDC and InsuranceSettlement contracts,
and the round-trip timings are in-process measurements. They should not be
interpreted as Internet latency or production-chain confirmation time. The
five successful Base Sepolia settlement receipts partially narrow the
local-chain limitation for the deployment and accepted-settlement path, but
do not validate blocked requests or production economics.

Third, the stale-ledger experiment uses one 1,000-ms observation window and
100 requests at each lag. It measures sensitivity to a controlled propagation
delay; it does not estimate a production distribution of synchronization
delays.

Fourth, the concurrency fixture is a reservation-boundary experiment with
eight workers and 200 trials per condition. It demonstrates the correctness
difference between a check-then-reserve race and an atomic reservation, but
does not benchmark a particular database lock, distributed transaction
protocol, or production queue. The concurrency fixture also does not exercise
the A2 business-state gate of the main benchmark. It uses a separate minimal
reservation class (`A2ReservationGate` in `simulator/boundary.py`) with two
integer predicates, duplicate `claim_id` and cumulative limit, and the
lock-free race is induced by an explicit 1.0-ms sleep between check and
reservation. The result shows the need for an atomic check-and-reserve, not
the behavior of the A2 gate implementation under load. Likewise, the
stale-ledger experiment calls no gate: a request counts as blocked when its
send time falls after the configured lag, so the reported block rates of
100%, 99%, 90%, and 50% follow arithmetically from the lag, the 1,000-ms
window, and 100 evenly spaced requests.

Fifth, the E2E clean confirmation is a second seed rather than a multi-seed
model benchmark, and the stress test has only 40 invalid documents from one
smaller local model. The results therefore support integration under the
specified fixtures, not model-independent generalization, and the stress run
shows that A2 does not fail closed when extraction changes the amount of a
valid claim (Section 5.5). The original seed-42 replay artifact is preserved for
provenance; it should not be pooled with the clean run as if both were
generated under one uninterrupted process. The LLM experiments used only two
local models, `qwen2.5:14b` for the original and clean runs and
`llama3.1:8b` for the stress run; dependence of the results on model scale
and model family is not examined here and is left to future work.

Sixth, the main benchmark uses one fixed ledger template per scenario
(S1--S4 and V0); across seeds and indices only the amount, identifiers,
nonce, and receipt hash vary. Because the gate is deterministic, the 1,000
observations per scenario and arm are repeated evaluations of the same
condition, not independent Bernoulli trials from a population of claims. The
Wilson intervals reported for the main benchmark treat 4,000 invalid and
1,000 valid observations as independent trials and therefore overstate
precision. They should be read as descriptive bounds for the fixture, not as
confidence intervals for the block or false-positive rate in a claims
population.

Seventh, the mixed benchmark is independent of the original S1--S4
generator only at the code level. `simulator/mixed_scenario.py` is a separate
module, but it imports the same `Ledger` and `PaymentRequest` models and
constants from `simulator/scenario.py`. Each of its nine classes is again a
fixed template in which only the amount, identifiers, and, for S1, one of
three policy statuses vary. Its labels are assigned by the same authors from
class definitions that coincide with A2's predicates, so there is no
externally labeled ground truth. The seed-level results are identical
(standard deviation 0), so the between-seed t intervals are degenerate, and
the 200 cases per class and seed are not independent samples.

Finally, the 29 references used in this draft were source-checked and are
documented in `paper/references_verified.md`. The list deliberately
distinguishes standards, specifications, peer-reviewed work, preprints,
software, and benchmarks. In particular, x402-spendguard, spend-guard, and
the x402 Agent Safety Bench [12, 13, 16] are used only as implementation or
industry-benchmark evidence, not as peer-reviewed theoretical support.
AP2 [4] is cited without asserting a publication year because the verified
specification page does not state one. A submission should still re-check
post-2026 literature and the exact protocol version before publication; no
unverified novelty claim is made here.

## 8. Reproducibility and Artifact Map

The final main run is identified in `summary.json` by source commit
`eab718745821dad33279703b7043cde379ed3d08`; the source tree was clean at
measurement time under the artifact-excluding dirty-check scope. The
artifact map is:

- [Table 1: confusion matrix](artifacts/table1_confusion.csv)
- [Table 2: latency](artifacts/table2_latency.csv)
- [Table 3: reason codes](artifacts/table3_reason_codes.csv)
- [Table 4: gas](artifacts/table4_gas.csv)
- [Table 5: boundary experiments](artifacts/table5_boundary.csv)
- [Figure 2: BR/FPR](artifacts/fig2_br_fpr.svg)
- [Hypothesis assessment](artifacts/hypotheses.json)
- [Anvil receipts and transaction hashes](artifacts/onchain_gas.json)
- [Aggregate run metadata and boundary summary](artifacts/summary.json)
- [LLM E2E metrics](artifacts/e2e_llm_metrics.csv)
- [LLM E2E events](artifacts/e2e_llm_events.jsonl)
- [LLM E2E manifest](artifacts/e2e_llm_manifest.json)
- [LLM E2E execution and failure log](artifacts/e2e_llm_experiment_log.md)
- [Clean E2E metrics](artifacts/e2e_llm_clean_run_metrics.csv)
- [Clean E2E events](artifacts/e2e_llm_clean_run_events.jsonl)
- [Clean E2E manifest](artifacts/e2e_llm_clean_run_manifest.json)
- [Stress E2E metrics](artifacts/e2e_llm_stress_metrics.csv)
- [Stress E2E events](artifacts/e2e_llm_stress_events.jsonl)
- [Stress E2E manifest](artifacts/e2e_llm_stress_manifest.json)
- [Independent mixed benchmark events](artifacts/mixed_independent_events.jsonl)
- [Independent mixed benchmark seed metrics](artifacts/mixed_independent_seed_metrics.csv)
- [Independent mixed benchmark summary](artifacts/mixed_independent_summary.json)
- [Independent mixed benchmark manifest](artifacts/mixed_independent_manifest.json)
- [Base Sepolia deployment and settlement](artifacts/testnet_base_sepolia.json)

All reported numerical results in this draft are transcribed from those
artifacts. The E2E artifact was generated at source commit
`93e03323e5f456143a0bb2056a6aade28c3f248a`; the experiment uses no real
customer, contract, or payment data. The clean and stress follow-ups were
generated at source commit
`43c4c8879b44a154be719f2f177e102b2fd42e94` and are intentionally reported
as separate runs. The independent mixed benchmark was generated at source
commit `ba46f4f` and is intentionally reported as a separate benchmark.

### Data availability

The source code, raw measurement outputs, and verification scripts that
support the findings of this study are available in the repository
https://github.com/leeyonsei78/open_x402_insurance_guard at tag
`x402-ksii-tiis-v1`. Raw outputs are stored under `data/` with SHA-256
checksums in `data/SHA256SUMS`, and `data/README.md` maps each file to the
tables and figures it reproduces. An archived copy of the tagged release is
available at [ZENODO_DOI]. All data are synthetic; no real customer,
contract, or payment data were used.

## 9. Conclusion

In the local synthetic testbed, static payment guardrails alone did not block
the four insurance business-state violations. Adding deterministic
business-state validation immediately before settlement changed the observed
invalid-claim BR from 0% for A1 to 100% for A2, with an observed A2 FPR of 0%
and a 30-µs gate p95. The additional boundary measurements show the
conditions required for that protection to remain meaningful: approval and
coverage reservation must be atomic under concurrency, and the gate's ledger
view must be fresh enough to contain the relevant policy transition. Local
Anvil receipts provide a concrete accepted-path settlement baseline, while
the synthetic and local design defines the limits of the conclusion.

## 10. References

[1] Fielding, R. (Ed.), Nottingham, M. (Ed.), & Reschke, J. (Ed.). (2022,
June). *RFC 9110: HTTP Semantics* (STD 97). Internet Engineering Task Force.
https://www.rfc-editor.org/rfc/rfc9110.html

[2] Fielding, R. (Ed.), Nottingham, M. (Ed.), & Reschke, J. (Ed.). (2022,
June). *RFC 9111: HTTP Caching* (STD 98). Internet Engineering Task Force.
https://www.rfc-editor.org/rfc/rfc9111.html

[3] x402 Foundation. *x402 Specification v2*. GitHub.
https://github.com/x402-foundation/x402/blob/main/specs/x402-specification-v2.md

[4] Google. *Agentic Payment Protocol (AP2), v0.2* — Specification. Accessed
2026-12-05. https://ap2-protocol.org/ap2/specification/

[5] OpenAI & Stripe. (2026). *Agentic Commerce Protocol (ACP)*, specification
`2026-04-17` (beta). https://github.com/agentic-commerce-protocol/agentic-commerce-protocol

[6] Ryan, B., Moxey, J., Meagher, T., Weinstein, J., & Kaliski, S. (2026,
September 9). *The "Payment" HTTP Authentication Scheme*. Internet-Draft
`draft-httpauth-payment-01`. IETF.
https://datatracker.ietf.org/doc/html/draft-httpauth-payment-01

[7] Li, Z., Wang, Q., & Wang, Z. (2026). *Five Attacks on x402 Agentic
Payment Protocol*. arXiv:2605.11781. https://arxiv.org/abs/2605.11781

[8] Jiang, K., Yu, M., Chang, Y., Jangid, M. K., Niu, J., Wang, C., & Zhang,
Y. (2026). *A Formal Analysis of Agent Payment Protocols*. arXiv:2609.00060.
https://arxiv.org/abs/2609.00060

[9] Al Amin, M., Rabbi, M. F., Jaif, H. R., & Reno, S. (2026). Compositional
Security for Blockchain-Based Agentic Commerce: Cross-Layer Binding,
Predicate-Constrained Settlement, and Evidence-Linked Verification in
AI-Agent Payments. *Engineering Reports*. DOI:
https://doi.org/10.1002/eng2.71062

[10] Xiang, Y., Perešíni, M., Lei, Y., Li, Y., Zhang, Y., Deppeler, A., Yuen,
T. H., Chen, S., Wang, Q., & Stiller, B. (2026). *AgentBank: Banking on
Blockchain Agentic Payments*. arXiv:2611.32389.
https://arxiv.org/abs/2611.32389

[11] Hua, C., Tsuchiya, T., Christin, N., & Fanti, G. (2026). *Holding Agents
Accountable with Verifiable Agent Insurance*. arXiv:2610.18230.
https://arxiv.org/abs/2610.18230

[12] x402spendguard project. (2026). *x402-spendguard* [Computer software].
GitHub. https://github.com/x402spendguard/x402-spendguard

[13] vulinh1704. (2026). *spend-guard* [Computer software]. GitHub.
https://github.com/vulinh1704/spend-guard

[14] Rebedea, T., Dinu, R., Sreedhar, M., Parisien, C., & Cohen, J. (2023).
*NeMo Guardrails: A Toolkit for Controllable and Safe LLM Applications with
Programmable Rails*. arXiv:2310.10501. https://arxiv.org/abs/2310.10501

[15] Wang, H., Poskitt, C. M., & Sun, J. (2026). *AgentSpec: Customizable
Runtime Enforcement for Safe and Reliable LLM Agents*. ICSE '26.
arXiv:2503.18666. https://arxiv.org/abs/2503.18666

[16] Fizzl. (2026). *x402 Agent Safety Bench* [Benchmark].
https://fizzl.eu/bench/

[17] Greshake, K., Abdelnabi, S., Mishra, S., Endres, C., Holz, T., & Fritz,
M. (2023). *Not what you've signed up for: Compromising Real-World
LLM-Integrated Applications with Indirect Prompt Injection*. arXiv:2302.12173.
https://arxiv.org/abs/2302.12173

[18] Zhan, Q., Liang, Z., Ying, Z., & Kang, D. (2024). *InjecAgent:
Benchmarking Indirect Prompt Injections in Tool-Integrated Large Language
Model Agents*. arXiv:2403.02691. https://arxiv.org/abs/2403.02691

[19] Debenedetti, E., Zhang, J., Balunovic, M., Beurer-Kellner, L., Fischer,
M., & Tramèr, F. (2024). *AgentDojo: A Dynamic Environment to Evaluate
Prompt Injection Attacks and Defenses for LLM Agents*. arXiv:2406.13352.
https://arxiv.org/abs/2406.13352

[20] Debenedetti, E., Shumailov, I., Fan, T., Hayes, J., Carlini, N., Fabian,
D., Kern, C., Shi, C., Terzis, A., & Tramèr, F. (2025). *Defeating Prompt
Injections by Design*. arXiv:2503.18813.
https://arxiv.org/abs/2503.18813

[21] Atzei, N., Bartoletti, M., & Cimoli, T. (2017). A Survey of Attacks on
Ethereum Smart Contracts (SoK). In *Principles of Security and Trust (POST
2017)*, LNCS 10204, 164--186. Springer. DOI:
https://doi.org/10.1007/978-3-662-54455-6_8

[22] Rodler, M., Li, W., Karame, G. O., & Davi, L. (2019). *Sereum:
Protecting Existing Smart Contracts Against Re-Entrancy Attacks*. NDSS 2019.
DOI: https://doi.org/10.14722/ndss.2019.23413

[23] Perez, D., & Livshits, B. (2021). *Smart Contract Vulnerabilities:
Vulnerable Does Not Imply Exploited*. In *30th USENIX Security Symposium
(USENIX Security '21)*. https://www.usenix.org/conference/usenixsecurity21/presentation/perez

[24] Raducu, R., Rodríguez, R. J., & Álvarez, P. (2022). Defense and Attack
Techniques Against File-Based TOCTOU Vulnerabilities: A Systematic Review.
*IEEE Access*. DOI: https://doi.org/10.1109/ACCESS.2022.3153064

[25] du Preez, A., Bhattacharya, S., Beling, P. A., & Bowen, E. (2024). Fraud
detection in healthcare claims using machine learning: A systematic review.
*Artificial Intelligence in Medicine*. DOI: 10.1016/j.artmed.2024.103061.
https://doi.org/10.1016/j.artmed.2024.103061

[26] Rabehaja, T., Pal, S., Hill, A., & Hitchens, M. (2023). A Blockchain-Based
Approach for Parametric Insurance Under Multiple Sources of Truth. *IEEE
Transactions on Services Computing*. DOI: 10.1109/TSC.2023.3296808.
https://doi.org/10.1109/TSC.2023.3296808

[27] Hao, M., Qian, K., & Chau, S. C.-K. (2023). *Privacy-preserving
Blockchain-enabled Parametric Insurance via Remote Sensing and IoT*.
arXiv:2305.08384. https://arxiv.org/abs/2305.08384

[28] Bloemen, R., Logvinov, L., & Evans, J. (2017). *EIP-712: Typed
structured data hashing and signing*. Ethereum Improvement Proposals.
https://eips.ethereum.org/EIPS/eip-712

[29] Kim, P. J., Britz, K., & Knott, D. (2020). *ERC-3009: Transfer With
Authorization*. Ethereum Improvement Proposals.
https://eips.ethereum.org/EIPS/eip-3009
