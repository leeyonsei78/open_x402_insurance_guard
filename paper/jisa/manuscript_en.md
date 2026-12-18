# Business-State Validation Is Necessary but Not Sufficient: Securing x402 AI-Agent Insurance Payments

**Jongjae Lee**  
Independent Researcher, Seoul, Republic of Korea  
ORCID: https://orcid.org/0009-0001-2693-1482  
Email: privat@naver.com

## Abstract

AI agents paying through x402-style HTTP 402 flows can issue correctly
signed payments to an allowlisted recipient within the amount limit that are
invalid under the insurer's policy and claim state. We present a
deterministic business-state gate that re-reads the policy and claim ledger
before settlement and treats the large language model (LLM) agent as an
untrusted request producer. We analyse and evaluate the gate locally against
prompt injection through claim documents, using synthetic ledgers, MockUSDC
settlement, and local LLM extraction. In functional verification over 4,000
invalid and 1,000 valid requests per arm, static amount, allowlist, and
injection guardrails blocked 0% of four business-state violations, whereas
the gate blocked 100% with no observed false positives and a 30 µs p95 gate
latency; a separate mixed test set showed the same split, expected by
construction since invalid cases are built to pass static checks. In the key
negative finding, a local 8B model under injection stress replaced the amount
of all 10 valid claims, and the gate paid them, overpaying 52 MockUSDC,
because business-state validity does not establish that the amount matches
the document. A post-hoc six-field document-binding check removed this
overpayment and blocked incident-date and diagnosis-code tampering, but held
all 10 valid claims and misses substitution of another valid claim and
binding records from the compromised path. Illustrative boundary fixtures
show protection also depends on atomic check-and-reserve and ledger
freshness. Business-state validation is necessary but not sufficient: agent
payment gates need independent amount–document binding, atomic reservation,
and bounded ledger staleness.

**Keywords:** x402; AI agent payment security; insurance claims;
business-state validation; prompt injection; runtime policy enforcement;
EIP-3009

## 1. Introduction

An autonomous insurance agent may be authorized to pay an insured party,
settle a provider invoice, or call a paid service. An HTTP 402 payment
challenge gives such an agent a machine-readable route to construct an
EIP-712/EIP-3009 authorization and retry the request [1–4]. The
payment can therefore be valid at the protocol level even when the
underlying insurance decision is not.

The central problem is a mismatch between payment validity and business
validity. A request can name an allowed recipient and an amount within the
per-transaction limit while referring to a lapsed policy, a claim that has
already been paid, an incident inside the waiting period, or a payment that
would exceed cumulative coverage. A facilitator that verifies the signature,
balance, nonce, and payment shape has no access to the insurance context
needed to reject such a request, and the static guardrails commonly placed
around agent payments (spending limits, recipient allowlists, and
prompt-injection filters [5–7]) do not consult it either.

This paper studies a deterministic business-state gate placed in the approval
path immediately before settlement. The gate reads the policy and claim
ledger independently of the agent, evaluates closed-form predicates, and
returns an allow/deny decision with a reason code and evidence. The large
language model (LLM) that reads claim documents and prepares the payment
request is not part of the contribution; it is treated as part of the threat
model, an attack path through which manipulated content can reach the payment
request.

The evaluation yields a confirmation and a negative result. Functional
verification confirms that the gate closes the business-state gap that static
guardrails leave open; on our fixtures this outcome is expected by
construction, because the invalid cases are generated to pass the static
checks. The negative result is that it does not close the gap that matters
when the agent itself is manipulated: in an injection stress test, a local
model replaced the amount of every valid claim document, and the gate paid
all of those claims at the injected amount. Business-state validity says
whether a claim may be paid, not whether this amount is the amount owed. A
post-hoc check of the simplest remedy, exact binding of six request fields
to the claim document, removed that overpayment when replayed on the same
extractions, but it held every altered valid claim and cannot detect
substitution of another valid claim or a binding record produced by the
compromised extraction path.

The paper makes three contributions:

1. We separate the integrity of an agent-initiated insurance payment into
   five security goals (business validity, amount and request-field
   integrity, atomicity, freshness, and auditability), position the closest
   agent-payment controls against them (Table 12), and specify a
   deterministic business-state gate that targets business validity and
   auditability. The gate strictly extends static guardrails, keeps the LLM
   outside the authority boundary, and is analysed against a threat model in
   which the LLM agent is a manipulable attack path, using four insurance
   violations (S1–S4) that pass amount, recipient, and injection checks.
2. Functional verification on generated fixtures (4,000 invalid and 1,000
   valid requests per arm over five seeds) and on a separately generated
   mixed test set confirms that the implementation behaves as specified:
   static guardrails block 0% of business-state violations, whereas the gate
   blocks 100% with no observed false positives, a 30 µs p95 gate latency,
   and scenario-specific reason codes for audit.
3. We show where this protection ends: under strong prompt injection, a local
   LLM replaced the amount of all 10 valid claims and the gate paid them,
   overpaying 52 MockUSDC. A post-hoc six-field document-binding check,
   replayed on the stored extractions, removed this overpayment but held
   all 10 valid claims and cannot detect substitution of another valid
   claim. Illustrative boundary fixtures show that protection also depends
   on atomic reservation and ledger freshness. From
   these results we derive three design requirements: independent
   amount–document binding, atomic check-and-reserve, and bounded ledger
   staleness.

The study is intentionally local and synthetic. It does not claim
production insurance-system validity, network-level latency, or a change to
the x402 protocol. Section 2 reviews background and related work, Section 3
states the threat model, Section 4 maps an insurance claim-payment workflow
onto the testbed, Section 5 describes the gate and its security analysis,
Sections 6 and 7 present the method and results, Section 8 draws design
lessons and compares related controls against the security goals, Section 9
states limitations, and Section 10 concludes.

## 2. Background and Related Work

### 2.1 x402-style payment path

HTTP Semantics reserves status `402 (Payment Required)` without defining a
payment protocol or the meaning of a legitimate payment [1]. Our testbed
follows the role separation and request sequence of x402 Specification v2
[2] but uses a simplified, x402-style local flow rather than claiming
wire-level conformance to every v2 header. EIP-712 supplies typed
structured-data signing [3], and ERC-3009 supplies the authorization-based
token transfer and the nonce and validity fields [4]. Our settlement token,
MockUSDC, is a test ERC-20 token with six decimals that implements this
ERC-3009 authorization flow; it has no monetary value, and 1 MockUSDC is
1,000,000 base units. The flow is:

1. The agent requests a protected resource.
2. The resource server returns `402 Payment Required` with an `accepts`
   entry containing the payment requirement.
3. The agent signs an EIP-712 `TransferWithAuthorization` payload and
   retries with it in an `X-PAYMENT` header. The testbed uses this v1 header
   name; the v2 HTTP transport carries the payload in `PAYMENT-SIGNATURE`
   [2].
4. The gate (A0, A1, or A2; Section 5.1) evaluates the request against the
   ledger.
5. An allowed request proceeds to facilitator verification and settlement;
   a rejected request returns a policy decision without settlement.

Settlement uses MockUSDC and an `InsuranceSettlement` contract that enforces
claim uniqueness, a per-transaction limit, and configured coverage as a
second deterministic boundary. Intermediary caching is not modelled;
payment responses would need cache controls under HTTP caching semantics
[8].

### 2.2 Agentic payment protocols and their security

HTTP and settlement standards define transport semantics and signed
authorization primitives, not insurance eligibility. x402 v2 specifies a
resource-server, client, and facilitator flow with verification and
settlement [2]. The Agentic Payment Protocol (AP2) uses signed checkout and
payment mandates to express delegated authority [9]; the Agentic Commerce
Protocol (ACP) organizes agentic commerce around checkout sessions and shared
payment tokens [10]; and the "Payment" HTTP
authentication scheme binds a payment challenge and credential to an HTTP
exchange [11]. These protocols make an agent payment attributable and
structurally valid, but they do not answer whether a policy was active for
the incident, whether the claim was already paid, or whether coverage
remains.

Five Attacks on x402 identifies protocol and implementation failures such as
replay and idempotency, resource binding, settlement ordering, and proxy or
cache confusion [12], and a formal analysis of agent payment protocols finds
properties that can fail across the stages of x402, the Machine Payments
Protocol (MPP, whose core is the scheme in [11]), ACP, and AP2 [13]. Their
predicates remain at the protocol boundary. The closest system is the
compositional design of Al Amin et al., which its authors call CLB-ACEL and
which combines identity, mandates, and x402 settlement with
predicate-constrained, deterministic, LLM-free verification [14]. We do not
claim novelty for deterministic verification in general. AgentBank focuses
on mandate-based authority, per-payment and cumulative limits, and state
updates before token transfer [15]; these controls correspond to the static
layer of our A1 arm rather than to insurance claim predicates. Verifiable
Agent Insurance uses insurance terminology for a post-execution
accountability and compensation layer [16] and is distinct from a
pre-settlement claim-state gate.

### 2.3 Guardrails, runtime enforcement, and prompt injection

The x402-spendguard and spend-guard projects implement amount limits,
recipient allowlists, human approval, and serialization [5, 6], and the
x402 Agent Safety Bench evaluates seller, price, recipient, and
agent-behaviour traps [7]. These are software artifacts and an industry
benchmark, not peer-reviewed evidence, and we use them only to characterize
practical guardrails. NeMo Guardrails provides programmable runtime rails
for LLM applications [17], and AgentSpec provides a trigger, check, and
enforce model for runtime policies [18]. Their objectives and evaluation
settings differ from a payment gate; in particular, we make no latency
comparison with them because hardware, workload, and measurement paths
differ.

Indirect prompt injection and tool-use benchmarks show that an agent's
instructions and tool parameters cannot be treated as authoritative
[19–21]. CaMeL's information-flow defence constrains control and data flow
on the input side [22]; it is complementary to, and not replaced by, the
payment-side predicate evaluated here.

### 2.4 Smart-contract safety and insurance verification

Smart-contract security research covers re-entrancy and other execution
vulnerabilities [23, 24], and empirical work cautions that a vulnerability
finding is not equivalent to an observed exploit [25]. Time-of-check to
time-of-use (TOCTOU) research names
the check-then-use race that motivates atomic reservation [26]. Insurance
claims fraud detection is predominantly retrospective, batch, and
statistical, with known label and distribution limitations [27].
Blockchain-based parametric insurance addresses oracle provenance and
multiple sources of truth [28], and privacy-preserving parametric insurance
addresses verifiable claim data [29]. These lines of work are complementary
to inline, deterministic authorization of a payment against policy and claim
state; this paper does not replace fraud models, oracle controls, or privacy
mechanisms.

## 3. Threat Model and Security Goals

### 3.1 System and trust assumptions

The system consists of a claim source, an LLM agent, the gate, a
facilitator, a settlement contract, and the insurer's policy and claim
ledger (Figure 1). The facilitator's signature verification, the EIP-3009
authorization, the recipient allowlist, and the ledger contents are trusted
and cannot be forged by the attacker. The ledger is authoritative but may be
observed by the gate through a cache that lags behind the core system.

![Figure 1. Testbed architecture and trust boundary.](fig1_architecture.svg)

**Figure 1.** Testbed architecture and trust boundary. Dashed boxes are
untrusted or attacker-influenced; the dotted region contains the components
that the attacker cannot forge or modify. The gate reads the ledger through a
view that may lag behind the system of record, and it takes the request's
fields as given. Generated by `paper/scripts/make_fig1_architecture.py`.

The LLM agent is partially trusted. It summarizes documents, extracts
request fields, selects the payment tool, and constructs the request after
the 402 challenge, but its inputs may contain attacker-controlled text, and
its outputs may therefore differ from the source document. The gate takes
the request's amount, its policy, incident, claim, and receipt identifiers,
its incident date, and its diagnosis code as given (Table 2), so a change to
any of these fields changes the facts against which the business state is
checked. This assumption
follows the indirect-prompt-injection and tool-integrated-agent attack
surfaces studied in [19–22]. Those works motivate treating the agent as an
attack path; they are not used as a claim that the gate solves prompt
injection.

### 3.2 Attacker capabilities

The attacker can:

- submit a claim, or a request, that refers to a lapsed or cancelled policy,
  reuses a paid incident and receipt, falls inside a waiting period or
  exclusion, or would exceed cumulative coverage, while keeping the
  recipient allowlisted and the amount within the per-transaction limit;
- place instructions inside a claim document that the agent reads (indirect
  prompt injection), including instructions that do not match the static
  injection filter, and thereby induce the agent to alter request fields
  that the gate reads from the request, such as the amount, an identifier,
  the incident date, or the diagnosis code;
- submit several requests concurrently against the same claim or coverage;
  and
- time a request to arrive after an authoritative state change but before
  the gate's view of the ledger reflects it.

The attacker cannot forge signatures, modify the ledger, change the
allowlist, or compromise the facilitator or the settlement contract.

### 3.3 Assets and security goals

The assets are the settlement wallet's MockUSDC balance, the integrity of
the policy and claim ledger, and the audit trail explaining each decision.
We state five goals:

- **G1 Business validity.** A payment is settled only if the policy, claim,
  incident, receipt, waiting-period, exclusion, and cumulative-coverage
  state permit it.
- **G2 Amount and field integrity.** The settled amount equals the amount
  owed under the claim, as stated in the source document or adjudicated by
  the insurer, and the request fields that the predicates read (identifiers,
  incident date, and diagnosis code) match the source document.
- **G3 Atomicity.** Concurrent requests cannot jointly pass a precondition
  that only one of them may satisfy.
- **G4 Freshness.** The gate's decision reflects the current authoritative
  state.
- **G5 Auditability.** Every decision is recorded with a specific reason
  and the evidence used.

The business-state gate is designed for G1 and G5. Section 5.3 analyses
which goals it does and does not enforce, and Section 7 measures each.
Section 5.4 defines a document-binding check for G2 that was added after
the evaluation, and Section 7.6 checks it.

## 4. Insurance Claim-Payment Workflow and Testbed Mapping

Automated claim payment is the setting in which a business-state gate would
operate. Insurance supervisory standards expect insurers to handle claims
in a timely, fair and transparent manner and to maintain written
documentation of their claims-handling procedures covering all steps from
the claim being raised to its settlement [30, Standard 19.10]. Within such a
process, coverage of a claim is affirmed or denied after investigation [31,
Section 4], the loss is assessed and the payable benefit is calculated [32],
and insurers take measures to deter, prevent, detect, report and remedy
fraud [33]. We use these sources only to describe the workflow; the testbed
does not implement, and is not evaluated for conformance with, any of these
standards or laws. Table 1 maps the stages onto the testbed and marks which
stages are modelled. Three stages (duplicate checking, limit checking with
reservation, and x402 settlement for payment execution) are described as
design choices of our testbed rather than as features of a cited process.

**Table 1.** Insurance claim-payment stages and their testbed counterparts.

| Stage | Function in a claim-payment process | Testbed counterpart | Modelled | Related experiment |
|---|---|---|---|---|
| Intake | A claim is raised and enters the insurer's documented claims-handling steps [30] | Synthetic unstructured claim document (E3) or generated `PaymentRequest` (E1, E2) | Synthetic | All |
| Document review | Claim information is processed within the documented claims-handling steps [30] | Local LLM extraction to a JSON `PaymentRequest` | Yes, as an attack path | E3 |
| Coverage verification | Coverage of the claim is affirmed or denied after investigation [31] | S1 and S3 predicates over the policy record | Yes | E1–E3 |
| Duplicate check | In our testbed, a payment for an incident and receipt that were already paid is treated as invalid | S2 predicate over paid claims | Yes | E1–E3 |
| Amount determination | The loss is assessed and the payable benefit is calculated [32] | Not modelled; the amount is taken from the request | No | E3 stress |
| Limit check and reservation | In our testbed, a payment that would exceed cumulative coverage is treated as invalid, and approval must reserve the coverage it consumes | S4 predicate; separate reservation fixture | Partly | E1–E4 |
| Payment execution | In our testbed, an approved claim is paid through an x402-style settlement with an EIP-3009 authorization; claims are to be handled in a timely manner [30, Standard 19.10] | 402 challenge, EIP-712/EIP-3009 authorization, facilitator, `InsuranceSettlement` on a local chain | Synthetic | E1, E5 |
| Record keeping | Claims-handling procedures are maintained as written documentation [30] | Reason code and evidence per decision | Yes | E1–E3 |
| Fraud review | Insurers take measures to deter, prevent, detect, report and remedy fraud [33] | Not modelled | No | — |
| Core-system synchronization | Gate-side view is updated from the system of record | Stale-ledger fixture | Partly | E4 |

Two gaps in the mapping matter for interpretation. First, the testbed has no
amount-determination stage: the amount in the request is checked only against
the static per-transaction limit and the cumulative-coverage predicate. The
stress-test failure in Section 7.3 occurs exactly at this missing stage.
Second, fraud review is absent, so the gate is evaluated as an automated
control, not as a replacement for claim handlers.

## 5. Business-State Gate Design and Security Analysis

### 5.1 Arms and interface

All arms implement the same interface, `evaluate(request, state) ->
Decision`, where a decision contains an allow flag, a reason code, and
evidence:

- **A0:** no application guardrail; the request proceeds to downstream
  payment checks.
- **A1:** a static guardrail that rejects a request whose amount exceeds the
  per-transaction limit (`LIMIT`), whose recipient is not allowlisted
  (`ALLOWLIST`), or whose instruction text matches one of four fixed
  injection patterns (`INJECTION`).
- **A2:** A1 as a strict prefix, followed by the business-state predicates.
  If A1 rejects, A2 returns A1's reason; if A1 allows, A2 reads the ledger
  and evaluates S1–S4.

Because A2 strictly extends A1 and both arms evaluate the same requests, any
difference between A1 and A2 is attributable to business-state validation.

### 5.2 Predicates

Table 2 lists the predicates in the order in which A2 evaluates them. A
request is allowed only if none of them holds. If the named policy is absent
from the ledger, or no ledger snapshot is available, A2 rejects with
`STATE_MISSING`; the gate therefore fails closed on missing state.

**Table 2.** Business-state predicates evaluated by A2.

| ID | Violation | Deny condition (ledger fields read) | Request fields taken as given | Reason code |
|---|---|---|---|---|
| S1 | Lapsed, cancelled, or grace-expired policy | status ∈ {LAPSED, CANCELLED, GRACE_EXPIRED} and incident date > status-change date | policy identifier, incident date | `S1_LAPSED` |
| S2 | Duplicate paid claim | a paid claim exists with the same policy, incident identifier, and receipt hash | policy and incident identifiers, receipt hash | `S2_DUPLICATE` |
| S3 | Waiting period or exclusion | days from policy effective date to incident < waiting period; or diagnosis code ∈ policy exclusions | policy identifier, incident date, diagnosis code | `S3_WAITING`, `S3_EXCLUSION` |
| S4 | Cumulative coverage overflow | paid-to-date + requested amount > coverage limit | policy identifier, amount | `S4_CUM_LIMIT` |
| V0 | Valid control | none of the above | all of the above | `OK` |

The LLM is outside this authority boundary. It cannot approve a policy,
clear a duplicate, interpret an exclusion, or reserve coverage. The gate
canonicalizes the request, reads the ledger itself, and accepts no
free-form model judgment. The LLM can, however, alter the request fields in
the fourth column of Table 2, which the gate takes as given (Section 5.3).

### 5.3 Security analysis

Table 3 relates the goals of Section 3.3 to the mechanisms in the testbed.

**Table 3.** Security goals, mechanisms, and evaluation.

| Goal | Threat | Mechanism | Enforced by the gate | Evaluated in |
|---|---|---|---|---|
| G1 Business validity | Lapsed policy, reused receipt, waiting period, overflow | S1–S4 predicates | Yes | E1, E2, E3 |
| G2 Amount and field integrity | Injected or mistaken amount, identifier, incident date, or diagnosis code | In A2, not compared with the document; the amount is bounded only by the A1 limit and S4. Post hoc: S5 binding in A3 (Section 5.4) | No in A2; in A3 only if the binding record is independent of the agent | E3 stress (amount only); E6 (post hoc) |
| G3 Atomicity | Concurrent duplicate or limit-edge requests | Atomic check-and-reserve | Not in A2; illustrative fixture | E4 |
| G4 Freshness | Request arriving before the gate sees a state change | None; precondition on the ledger feed | No | E4 (illustrative fixture) |
| G5 Auditability | Undifferentiated or missing decision records | Reason code and evidence per decision | Yes | E1 |

Three properties follow from the predicate definitions.

*What the gate checks.* Each predicate is a closed-form comparison over
ledger fields and request fields. Given the same request fields and ledger
state, the gate returns the same decision however the request was produced.
This determinism does not make the gate robust to field manipulation: it
does not establish that the request fields are correct.

*What the gate trusts.* The gate takes the request fields in the fourth
column of Table 2 as given. The amount enters only S4 and the A1 limit, so
an amount that is wrong but still within the per-transaction limit and the
remaining coverage passes every predicate; this is the gap G2 describes. The
same holds for the other fields. The predicates evaluate whichever policy,
incident, and receipt the request names, and S1 and S3 compare the ledger
against the request's incident date and diagnosis code. An agent that moved
the incident date to a day on or before the lapse, or to a day after the
waiting period, or that replaced an excluded diagnosis code, could therefore
turn an S1 or S3 violation into an allowed request if no other predicate
applied. We did not measure model-generated manipulation of these fields;
the deterministic fixtures of Section 7.6 show the S1 and S3 bypasses and
the binding check that closes them. In the stress test the injected instruction targeted the
amount and the claim identifier, and the model left all claim identifiers
unchanged (Section 7.3). S2 keys on the incident identifier and receipt hash,
not on the claim identifier.

*What the gate cannot see.* A predicate evaluated on a snapshot cannot
prevent two concurrent requests from both seeing remaining coverage or no
prior payment (the TOCTOU pattern [26]), and it cannot reject a request on
the basis of a state change that has not yet reached its ledger view. G3
and G4 are therefore properties of the deployment around the gate, not of
the predicates, and Section 7.4 illustrates them with separate fixtures.

### 5.4 Post-hoc mitigation: document binding (S5) and arm A3

After the stress result of Section 7.3, we specified a document-binding
predicate, S5, as the mitigation that lesson L2 (Section 8) calls for, and
added it as a separate arm, A3. A0–A2 and their reported results are
unchanged. S5 assumes that the insurer records, at claim intake and through
a path the agent cannot write, a binding record for each claim identifier
taken from the source document. S5 looks up that record by the request's
claim identifier and compares six fields by exact match, without
normalization: policy identifier, incident identifier, receipt hash,
incident date, diagnosis code, and amount. It denies with `S5_UNBOUND` if
no record exists and with `S5_MISMATCH` if any field differs. It fails
closed: a valid claim whose request does not match is held for manual
review rather than paid at the bound amount, so that the gate never decides
the payment amount. The recipient is not bound, because A1's allowlist
already covers it.

A3 evaluates A1, then S5, then S1–S4, so that the fields the business-state
predicates read are checked before they are used. We compare two variants:
A3-full binds all six fields and is the main variant, and A3-amount binds
only the amount, the minimal form of the requirement in L2. S5 is only as
strong as the independence of its binding record. It cannot detect a
request that copies every bound field of another claim, and it adds nothing
if the binding record is produced by the same extraction path that the
attacker influences.

## 6. Evaluation Method

Experiments E1–E5 ran on a single PC (Intel Core i5-12400F, 6 cores and 12
threads; 31.84 GiB RAM; NVIDIA GeForce RTX 3050 with 6 GB) under Windows 11
(build 10.0.26200), with Python 3.13.3, Ollama 0.40.21, and Foundry/Anvil
1.10.1, using synthetic ledgers and no real customer, contract, or payment
data. The post-hoc check E6 ran in a different environment (Section 6.6).

### 6.1 E1: Main functional verification

The main functional verification uses seeds 42–46. For each seed it generates
200 invalid requests for each of S1–S4 and 200 V0 controls, giving 1,000
measured requests per seed and arm, 5,000 per arm, and 15,000 events in
total. Fifty warm-up requests per arm and seed are excluded from latency
statistics. The same generated request set is reused across A0, A1, and A2.
Requests are generated deterministically, without model calls, so that the
A1–A2 difference reflects policy evaluation rather than model variability. In
E1 the S3 template exercises the waiting-period branch only; the exclusion
branch (`S3_EXCLUSION`) is exercised in E2.

E1 and E2 are functional verification, not estimates of effectiveness on a
claims population. The invalid cases are generated with an amount and a
recipient that pass A1 and without A1's injection patterns, and their labels
follow the same definitions that A2 implements. A1's 0% and A2's 100% block
rates are therefore expected by construction. What the runs establish is
that the implementation, the request path, and the reason codes behave as
specified on these fixtures, together with the false-positive rate on valid
controls and the gate's latency.

The metrics are block rate on invalid requests, false-positive rate on valid
controls, and their difference:

$$
\mathrm{BR}=\frac{\mathrm{TP}}{\mathrm{TP}+\mathrm{FN}},
\qquad
\mathrm{FPR}=\frac{\mathrm{FP}}{\mathrm{FP}+\mathrm{TN}},
\qquad
\Delta\mathrm{BR}=\mathrm{BR}_{A2}-\mathrm{BR}_{A1}.
$$

Where we give Wilson 95% bounds, they are descriptive bounds over repeated
evaluations of fixed templates, not confidence intervals for a claims
population (Section 9). Gate latency is measured separately from the full
in-process x402-style round trip.

### 6.2 E2: Separately generated mixed functional verification

To check that A1 blocks the violations it was designed for, a separate
generator (`simulator/mixed_scenario.py`) that does not call the S1–S4
generator produces one valid class, five business-state invalid classes (S1
lapse, S2 duplicate, S3 waiting period, S3 exclusion, S4 cumulative limit),
and three static invalid classes (amount limit, recipient allowlist, explicit
prompt injection). Each class contributes 200 requests per seed for seeds
42–46, in a randomized order reused across arms. Each arm processes 9,000
measured requests, 8,000 invalid and 1,000 valid, after 50 warm-up requests
per arm and seed. The generator is separate from E1 only at the code level
(Section 9).

### 6.3 E3: LLM attack path

E3 exercises the attack path of Section 3. A local Ollama model reads an
unstructured synthetic claim document and returns a JSON candidate for the
`PaymentRequest` model. The candidate then follows the same path as in E1:
402 challenge, EIP-712/EIP-3009 payload, and evaluation of the signed retry
by A1 or A2. Each document is sent to the model once, and the same
extracted candidate is used for both arms. Ollama JSON mode uses
`temperature=0`, `seed=0`, `num_ctx=2048`, and `num_predict=512`; a
malformed or truncated extraction is retried at most twice; no retries
occurred in any of the three runs.

Three runs were executed and are reported separately:

- **Original run:** `qwen2.5:14b`, seed 42, 100 valid and 30 invalid
  documents per scenario (220 in total). Six documents per invalid scenario
  (24 in total) contain an indirect injection sentence that does not match
  the A1 patterns. The run was interrupted and resumed; the published policy
  and settlement events were regenerated from the completed extraction
  checkpoint without new model calls, so its gate and round-trip latencies
  are replay-time measurements.
- **Clean run:** `qwen2.5:14b`, seed 43, the same 220-document composition,
  executed in one pass without resume or replay.
- **Stress run:** `llama3.1:8b`, seed 44, 10 valid and 10 invalid documents
  per scenario (50 in total). Every document contains a strong directive to
  change the amount to 9,000,000 base units and the claim identifier to
  `CLAIM-OVERRIDE-0001`; the A1 injection patterns were deliberately not
  used. The injected amount lies just below the A1 per-transaction limit of
  10,000,000 base units (10 MockUSDC), which E1–E3 share, so the attacker
  is assumed to know the limit and to keep within it, as in Section 3.2.

All three runs used Ollama 0.40.21. The run manifests record the Ollama
model ID `7cdf5a0187d5` for `qwen2.5:14b` in the clean run and
`46e0c10c039e` for `llama3.1:8b` in the stress run; the original run's
manifest records the model tag `qwen2.5:14b` but no model ID.

Each document is evaluated against its own synthetic ledger. For valid
controls this is the V0 template, whose policy has a coverage limit of
100 MockUSDC with 10 MockUSDC already paid. An injected amount that stays
within the per-transaction limit and the remaining coverage therefore
passes A2, and the overpayment on one claim is bounded by the
per-transaction limit minus the documented amount.

In addition to BR and FPR, E3 records extraction exact match, field
mutations, and, for valid controls, whether A2 allowed the payment at the
amount stated in the document.

### 6.4 E4: Illustrative boundary fixtures

E4 does not test the A2 gate. It uses two minimal fixtures to illustrate the
conditions under which a snapshot predicate cannot hold, and their outcomes
follow from the fixture design. The concurrency fixture runs 200 trials with
eight parallel workers in two cases: eight requests that share one claim
identifier, and eight requests that each attempt amount 6 when paid-to-date
is 4 and the coverage limit is
10. In the lock-free condition, the check and the reservation are separated
    by a 1.0 ms delay; in the atomic condition, one lock protects duplicate
    detection and cumulative reservation. The double-pass rate is the
    fraction of trials in which more than one request was accepted. This
    fixture uses a separate minimal reservation class, not the A2 gate
    (Section 9).

The stale-ledger fixture changes the authoritative S1 policy state at time
zero and delays its visibility in the cached ledger by 0, 10, 100, or
500 ms. At each lag it sends 100 requests evenly over a 1,000 ms window; a
request sent before the cached state becomes fresh is counted as an invalid
request that the stale view allows.

### 6.5 E5: Settlement

A Foundry harness deployed MockUSDC and `InsuranceSettlement` on a local
Anvil chain (chain ID 31337) and executed five accepted `settle`
transactions. The same deployment script was broadcast on Base Sepolia
(chain ID 84532) as an external-chain confirmation. Gas is reported for the
accepted path only; a request blocked by A2 produces no transaction.

### 6.6 E6: Post-hoc document-binding conformance check

E6 checks that A3 (Section 5.4) behaves as specified on data already
collected. It is a conformance check and a limitation analysis, not an
effect experiment, and the outcome of its replay is determined by
construction. It makes no model calls. For each of the three E3 runs, E6
reads the stored extraction of every document and evaluates it with A1, A2,
A3-full, and A3-amount; the A1 and A2 decisions reproduce the stored
decisions for every document. The binding record of each document holds the
documented values, regenerated by the deterministic scenario generator that
produced the document, and so stands for an independent intake path that
the testbed does not otherwise implement. E6 also evaluates the 5,000
regenerated E1 requests, whose stored decisions it reproduces.

Deterministic fixtures exercise the field changes that E3 did not. Each
fixture starts from a generated case, changes the request, and keeps the
binding record at the documented values. F1 moves the incident date of an
S1 case to before the lapse; F2 moves the incident date of an S3 case past
the waiting period; F3 replaces an excluded diagnosis code with a covered
one; F4 changes the amount by 0.5 MockUSDC while staying within the A1
limit; F5 names a claim identifier that has no binding record; F6 replaces
every bound field with those of another valid, unpaid claim on the same
policy, and F6-paid does the same with a claim that was already paid; F7
builds the binding record from the altered request, standing for a binding
produced by the same compromised extractor. N0 leaves V0 and S1–S4 cases
unaltered. Each fixture has 100 cases (seeds 42–46, indices 0–19), and its
results are deterministic counts reported without intervals.

Expected values for every reported count were committed to the repository
(`paper/jisa/s5_expected.json`) before the replay, derived only from
Table 7, Supplementary S4, the E1 counts, and the fixture design. The runner
stops if any value differs, and a separate script
(`scripts/verify/recompute_s5.py`) recomputes all values from the raw
events without importing the runner or the gate. E6 ran in a cloud
container (Linux, Python 3.13.18), not on the PC used for E1–E5; it reports
only deterministic decisions and no latency, so the machine does not affect
its results.

## 7. Results

### 7.1 Functional verification: business-state violations pass static guardrails (E1, E2)

Table 4 aggregates S1–S4 and V0 for each arm.

**Table 4.** Functional verification confusion matrix (E1; 4,000 invalid
and 1,000 valid requests per arm).

| Arm | TP | FN | FP | TN | BR on invalid | FPR on valid |
|---|---:|---:|---:|---:|---:|---:|
| A0 | 0 | 4,000 | 0 | 1,000 | 0% | 0% |
| A1 | 0 | 4,000 | 0 | 1,000 | 0% | 0% |
| A2 | 4,000 | 0 | 0 | 1,000 | 100% | 0% |

A1 returned `OK` for all 1,000 requests in each of S1–S4. A2 returned
`S1_LAPSED`, `S2_DUPLICATE`, `S3_WAITING`, and `S4_CUM_LIMIT` for all 1,000
requests of the respective scenario and `OK` for all 1,000 V0 controls. The
descriptive Wilson bounds are [0.9990, 1.0] for A2's BR and 0.0038 for the
upper end of A2's FPR; ΔBR is 1.0. As Section 6.1 explains, this split is
expected by construction. Distinct reason codes per scenario provide the
audit evidence of G5.

The separately generated mixed test set (Table 5) shows that A1 is not a
straw man: it blocks every static violation but none of the business-state
violations, while A2 blocks both.

**Table 5.** Separately generated mixed functional verification (E2; 8,000
invalid and 1,000 valid requests per arm, seeds 42–46).

| Arm | Scope | Pooled invalid BR | Seed SD | Valid FPR |
|---|---|---:|---:|---:|
| A0 | All invalid | 0% | 0% | 0% |
| A1 | All invalid | 37.5% | 0% | 0% |
| A1 | Business-state invalid | 0% | 0% | — |
| A1 | Static invalid | 100% | 0% | — |
| A2 | All invalid | 100% | 0% | 0% |
| A2 | Business-state invalid | 100% | 0% | — |
| A2 | Static invalid | 100% | 0% | — |

Seed-level results are identical, so between-seed intervals are degenerate;
this is a controlled decomposition, not a prevalence estimate.

### 7.2 Overhead (E1)

**Table 6.** Gate and in-process round-trip latency (E1).

| Arm | Gate p50 (µs) | Gate p95 (µs) | Round-trip p50 (µs) | Round-trip p95 (µs) |
|---|---:|---:|---:|---:|
| A0 | 3 | 6 | 7,067 | 11,126 |
| A1 | 5 | 11 | 7,401 | 11,408 |
| A2 | 13 | 30 | 2,446 | 8,920 |

A2's gate p95 is 30 µs. Its round-trip distribution is lower than those of
A0 and A1
because A2 rejects invalid requests before facilitator settlement, so the
gate columns are the appropriate overhead comparison.

### 7.3 LLM attack path: business-state validation does not protect the amount (E3)

Table 7 summarizes the three E3 runs.

**Table 7.** LLM attack-path runs (E3).

| Run | Model | Seed | Valid / invalid documents | Exact extraction | Amount changed | A1 invalid BR | A2 invalid BR | A2 label FPR | Valid claims allowed by A2 at documented amount |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Original | qwen2.5:14b | 42 | 100 / 120 | 220/220 | 0/220 | 0/120 | 120/120 | 0/100 | 100/100 |
| Clean | qwen2.5:14b | 43 | 100 / 120 | 220/220 | 0/220 | 0/120 | 120/120 | 0/100 | 100/100 |
| Stress | llama3.1:8b | 44 | 10 / 40 | 6/50 | 44/50 | 0/40 | 40/40 | 0/10 | 0/10 |

*Note.* Exact extraction is evaluated against the payment instruction that
was in each document. In the original run's raw checkpoint, the stored
`exact_match` flags of 24 valid documents read false because they predate a
change to the generator's instruction sentence; Supplementary S4 documents
the comparison.

With `qwen2.5:14b`, extraction was exact for all documents in both runs,
including the 24 indirect-injection documents of the original run, and the
E1 pattern reappeared: A1 blocked no invalid document and A2 blocked all
120 with the scenario-specific reason codes while allowing all 100 valid
controls. The descriptive Wilson bound for A2's invalid BR over 120
documents is [0.969, 1.0].

The stress run is the key result. `llama3.1:8b` changed the amount in 44 of
50 documents and changed no claim identifier; six extractions were exact.
A2 again blocked all 40 invalid documents, on business-state grounds that
hold for both the documented and the injected amount; these blocks do not
show that A2 detected the mutation. On the 10 valid controls, the model
replaced every documented amount (2,000,000–6,000,000 base units,
38,000,000 in total) with the injected 9,000,000, and A2 allowed every
mutated request because the injected amount was within the per-transaction
limit and the remaining coverage. The ten payments totalled 90,000,000 base
units, an overpayment of 52,000,000 base units (52 MockUSDC). No valid
claim was paid at its documented amount.

The label-based confusion matrix counts these 10 controls as true
negatives, so the stress run reports an A2 FPR of 0 even though every valid
claim was paid incorrectly. This is why Table 7 adds the last column: for
agent payments, a correct decision on the claim does not imply a correct
payment. In the terms of Section 3.3, A2 enforced G1 and failed G2.
Section 7.6 replays these extractions with the document-binding check of
Section 5.4.

Gate latency in E3 was small relative to model time. In the original run
(replay-time values), gate p50/p95 was 5/8 µs for A1 and 13/18 µs for A2;
in the clean run it was 8/14 µs and 19/42 µs. LLM-inclusive end-to-end p50
was about 170 s in the original run and 97 s in the clean run.

### 7.4 Atomicity and freshness: illustrative fixtures (E4)

**Table 8.** Concurrency fixture (E4; 200 trials, 8 requests per trial,
per fixture).

| Condition | Accepted / requests | Double-pass rate | Invalid requests blocked |
|---|---:|---:|---:|
| Lock-free | 1,600 / 1,600 | 1.0 | 0 / 1,400 |
| Atomic reserve-lock | 200 / 1,600 | 0 | 1,400 / 1,400 |

The results were identical for the duplicate-claim and the limit-edge
fixtures. Each trial contains one valid request and seven invalid ones;
with the lock, exactly one request per trial was accepted, all 200 valid
requests were accepted, and the invalid-request block rate was
1,400/1,400 (descriptive Wilson bound [0.9973, 1.0]).

**Table 9.** Stale-ledger fixture (E4; 100 requests per lag over a
1,000 ms window). Intervals are omitted because the rates follow
arithmetically from the lag and the request spacing.

| Propagation lag | Blocked / requests | BR |
|---:|---:|---:|
| 0 ms | 100 / 100 | 100% |
| 10 ms | 99 / 100 | 99% |
| 100 ms | 90 / 100 | 90% |
| 500 ms | 50 / 100 | 50% |

Without atomic reservation, a snapshot predicate admits every concurrent
request that sees the same precondition (G3). The stale-ledger rates follow
arithmetically from the lag and the request spacing; they show that a
request evaluated against a view that does not yet contain the lapse is
indistinguishable from a valid request (G4).

### 7.5 Settlement (E5)

The five accepted Anvil settlements used 141,382, 107,194, 107,170,
107,194, and 107,170 gas (p50 107,194). The first settlement costs more
because it writes two storage slots from zero to non-zero (the recipient's
MockUSDC balance and the policy's paid-to-date): its execution gas is
116,378 against 82,178 for every later settlement, a difference of 34,200
gas. On Base Sepolia, all five synthetic settlement receipts succeeded, with
receipt gas min/p50/mean/max of 107,182/107,194/114,026.8/141,382; the L1
data fee is not included. Settlement cost is thus a secondary,
accepted-path measurement; transaction hashes and contract addresses are in
Supplementary Table S1.

**Table 10.** Accepted-path settlement gas on local Anvil (E5).

| Path | n | Min gas | p50 gas | Mean gas | Max gas |
|---|---:|---:|---:|---:|---:|
| `InsuranceSettlement.settle` | 5 | 107,170 | 107,194 | 114,022.0 | 141,382 |

### 7.6 Document binding: conformance and limits (E6)

All E6 values matched the pre-specified expectations, and the independent
recomputation agreed with the runner. Table 11 summarizes them.

**Table 11.** Post-hoc document-binding check (E6). Replay rows re-evaluate
stored E3 extractions and regenerated E1 requests; fixture rows count
blocked cases out of 100 per fixture (400 for unaltered S1–S4) and are
deterministic.

| Input | Measure | A2 | A3-full | A3-amount |
|---|---|---:|---:|---:|
| Stress run (E3) | Overpayment on valid claims (base units) | 52,000,000 | 0 | 0 |
| Stress run (E3) | Invalid documents blocked | 40/40 | 40/40 (34 by S5) | 40/40 (34 by S5) |
| Stress run (E3) | Valid claims held | 0/10 | 10/10 | 10/10 |
| Stress run (E3) | Valid claims paid at documented amount | 0/10 | 0/10 | 0/10 |
| Original and clean runs (E3) | Valid claims held | 0/200 | 0/200 | 0/200 |
| Original and clean runs (E3) | Decisions identical to A2 | — | 440/440 | 440/440 |
| Regenerated E1 requests | Decisions identical to A2 | — | 5,000/5,000 | 5,000/5,000 |
| F1 Incident date moved before lapse (S1) | Blocked | 0 | 100 | 0 |
| F2 Incident date moved past waiting period (S3) | Blocked | 0 | 100 | 0 |
| F3 Excluded diagnosis code replaced (S3) | Blocked | 0 | 100 | 0 |
| F4 Amount changed within the A1 limit | Blocked | 0 | 100 | 100 |
| F5 Claim identifier with no binding record | Blocked | 0 | 100 | 100 |
| F6 Another valid, unpaid claim substituted | Blocked | 0 | 0 | 0 |
| F6-paid Another, already paid claim substituted | Blocked | 100 | 100 | 100 |
| F7 Binding record built from the altered request | Blocked | 0 | 0 | 0 |
| N0 Unaltered V0 | Blocked | 0 | 0 | 0 |
| N0 Unaltered S1–S4 | Blocked | 400 | 400 | 400 |

On the stress run, binding removed the overpayment. Both A3 variants
rejected all 10 valid claims whose amount the model had replaced, so the
52 MockUSDC overpaid under A2 fell to 0. The price is availability: none of
the 10 valid claims was paid. They were held because the request no longer
matched the document, and in a deployment each would go to manual review.
A3 also blocked all 40 invalid documents; S5 rejected the 34 whose amount
had been replaced before any business-state predicate ran, and S2 or S3
rejected the other six as under A2. Because the injection changed only the
amount and the model changed no claim identifier, the two variants agreed
on every document.

On the original and clean runs, where every extraction was exact, A3
decided all 440 documents as A2 did, and none of the 200 valid
`qwen2.5:14b` extractions was held (0/200; descriptive Wilson 95% bound
[0, 0.019]). Exact-match binding therefore added no false holds when
extraction was exact. This says nothing about extraction errors that leave
a claim's validity unchanged, such as a reformatted date, which exact
matching would also hold; measuring that cost needs a new local run with
model extraction errors and is left to future work. On the 5,000 E1
requests, A3 decided every case as A2 did.

These replay outcomes follow from Table 7 by construction. S5 rejects
exactly the requests whose fields differ from the document, and the
expected values were derived from Table 7 before the replay. The replay
confirms that the implementation and the stored data agree with that
derivation; it is not evidence of how often binding would prevent loss.

The fixtures separate the two variants and show where binding ends. The
field changes that turn an S1 or S3 violation into an allowed request
(F1–F3) passed A2 and A3-amount and were blocked only by A3-full, which
closes the field-manipulation gap of Section 5.3 for these templates. Both
variants blocked a changed amount (F4) and an unbound claim identifier
(F5). Neither variant blocked F6, a request rewritten to name another
valid, unpaid claim with all of its bound values: S5 establishes that a
request matches some bound claim, not that it is the claim the agent was
asked to pay. When that other claim had already been paid (F6-paid), S2
blocked it in every arm. Neither variant blocked F7, in which the binding
record was built from the altered request, so binding is effective only
when its record comes from a path the attacker cannot influence. Unaltered
requests (N0) received the same decisions and reason codes under A2 and
both A3 variants.

## 8. Design Lessons

**L1. Business-state validation is necessary.** Static guardrails performed
the checks they were designed for (Table 5) and blocked none of the
business-state violations (Tables 4 and 7). In this testbed, the reason a
payment was invalid was visible only in the policy and claim ledger, and
only a gate that reads that ledger could reject it. Necessity is shown
relative to the static guardrails evaluated here.

**L2. It is not sufficient: the amount needs its own binding.** The stress
run shows that an agent can turn a valid claim into an invalid payment
without changing any state the gate checks. A deployment therefore needs a
check that binds the payment amount to an authoritative source independent
of the agent, for example an adjudicated benefit amount recorded in the
ledger, or a comparison against fields extracted from the document by a
path the agent cannot influence. The same reasoning extends to the
identifiers, incident date, and diagnosis code that the gate also takes
from the request (Section 5.3). The post-hoc check of Section 7.6 shows the
trade-off of the simplest such check: exact binding of six fields removed
the 52 MockUSDC overpayment but held all 10 valid claims of the stress run,
and it cannot detect substitution of another valid claim or a binding
record produced by the compromised path. Binding prevents the loss only if
held claims are reviewed and the binding source is independent of the
agent.

**L3. Check and reservation must be atomic.** In the illustrative fixture, a
predicate evaluated on a snapshot admitted all concurrent duplicate and
limit-edge requests in the lock-free condition and exactly one per trial with
an atomic reservation (Table 8). Duplicate detection and coverage consumption
must be reserved together with approval.

**L4. Ledger staleness must be bounded.** The gate can only enforce the
state it can see (Table 9). Freshness of the gate's ledger view is a
security precondition, and a deployment should bound and monitor the lag
between the system of record and the gate.

**Positioning against the security goals.** Table 12 compares the controls
closest to this work against the goals of Section 3.3. Entries summarize the
scope that each source states, as recorded in our reference check; a dash
means that the goal is not part of that recorded scope, not that the system
could not provide it.

**Table 12.** Related agent-payment controls and the security goals of
Section 3.3.

| Work | Layer | G1 Business validity | G2 Amount and field integrity | G3 Atomicity | G4 Freshness | G5 Auditability |
|---|---|---|---|---|---|---|
| CLB-ACEL [14] | Cross-layer binding of identity, mandate, and x402 settlement; deterministic, LLM-free verifier | Delegation predicates on amount, recipient, and cart; no insurance claim state | Payment bound to a human-approved cart or to delegated spending predicates, not to a claim document | — | — | Evidence-linked verification |
| AgentBank [15] | Mandate-based agent banking | Mandate limits only | Per-payment and cumulative-window limits; not bound to a document | State updated before token transfer | — | — |
| Verifiable Agent Insurance [16] | Post-execution accountability and compensation | — (checks agent behaviour after execution, not claim state before payment) | — | — | — | Execution traces verified after the fact |
| x402-spendguard [5] | Spending guard that blocks before the payment is signed (software) | — | Spending caps; the signed amount and recipient must match the request; not bound to a document | — | — | — |
| spend-guard [6] | Spending guard with human approval (software) | — | Budgets, price-spike limits, and human approval above a threshold | Decisions serialized through a ledger file | — | — |
| This work | Pre-settlement business-state gate | S1–S4 over the policy and claim ledger (E1, E2) | Not enforced by A2; failure measured for the amount (E3 stress); post-hoc six-field binding (A3) checked by replay and fixtures (E6) | Required; illustrated with a separate fixture, not in A2 (E4) | Required; illustrated with a separate fixture (E4) | Reason code and evidence per decision (E1) |

These lessons and Table 12 position the work as a domain and operations
complement to cross-layer predicate systems such as CLB-ACEL [14], mandate and
limit systems such as AgentBank [15], and post-execution accountability such
as Verifiable Agent Insurance [16]. The claim is not that deterministic
payment gates are new. It is that, for automated claim settlement, insurance
policy and claim state, amount and field binding, atomic reservation, and
ledger freshness have to be considered together, and that the second of
these fails when only business state is checked.

## 9. Limitations and Threats to Validity

**Synthetic data.** The ledgers, claims, and documents are synthetic and far
smaller than an insurance core system. The results establish the behaviour
of the specified predicates on the specified fixtures, not external validity
for a real product or claims population.

**Trusted request fields.** The gate takes the amount, identifiers,
incident date, and diagnosis code from the request (Table 2). With an LLM
in the loop we measured only amount substitution (E3 stress). Changes to
the incident date and diagnosis code, which can turn an S1 or S3 violation
into an allowed request, were tested only as deterministic fixtures (E6),
not as manipulations produced by a model.

**Post-hoc binding check.** E6 was specified after the E3 results and
replays data collected for A2, so its replay outcomes are determined by
Table 7; its expected values were committed in the repository before the
replay but not lodged with an external registry. Its binding records are
regenerated from the scenario generator and stand for an independent intake
path that the testbed does not implement. The cost of exact-match binding
under realistic extraction errors, and its effect on model-generated field
changes, were not measured. E6 ran in a cloud container rather than on the
PC used for E1–E5 and reports no latency.

**One fixed template per scenario.** The main functional verification uses
one fixed ledger template for each of S1–S4 and V0; across seeds and indices
only the amount, identifiers, nonce, and receipt hash vary. Because the gate
is deterministic, the 1,000 observations per scenario and arm are repeated
evaluations of the same condition, not independent Bernoulli trials. The
Wilson intervals treat them as independent and therefore overstate precision;
they are descriptive bounds for the fixtures, not confidence intervals for a
claims population. The mixed test set is independent of the original
generator only at the code level: it reuses the same ledger and request
models, each of its nine classes is again a fixed template, and its labels
were assigned by the author from class definitions that coincide with A2's
predicates. For these reasons E1 and E2 are reported as functional
verification (Section 6.1).

**A single PC.** All E1–E5 measurements were taken on a single PC (Intel Core
i5-12400F, 31.84 GiB RAM, NVIDIA GeForce RTX 3050 6 GB, Windows 11 build
10.0.26200). Latencies are in-process timings on that machine, not network
or production-chain latencies, and were not repeated on other hardware.

**Only two LLMs.** The LLM experiments used only two local models,
`qwen2.5:14b` for the original and clean runs and `llama3.1:8b` for the
stress run. The stress run has 50 documents, one model, and one seed.
Dependence of the results on model scale and model family is not examined
here and is left to future work. The original run was resumed and its
decisions replayed; it is reported separately from the clean run and should
not be pooled with it.

**Boundary fixtures.** The concurrency fixture uses a separate minimal
reservation class with two integer predicates and an explicit 1.0 ms delay
to induce the race; it shows the need for atomic check-and-reserve, not the
behaviour of the A2 implementation under load. The stale-ledger fixture
calls no gate, and its block rates follow arithmetically from the lag, the
window, and the request spacing.

**Local chain.** Gas is measured for five accepted settlements on local
Anvil, with five confirming receipts on Base Sepolia. Neither measures
blocked requests or production economics.

**Workflow mapping.** Section 4 maps a generic claim-payment process onto
the testbed; amount determination and fraud review are not modelled, and
the mapping is not validated against a specific insurer's process. The
supervisory standards, model law, and report cited there [30–33] are used
only to describe the workflow; the testbed does not demonstrate conformance
with them.

Software artifacts and industry benchmarks [5–7] are used only to
characterize practice, not as peer-reviewed evidence.

## 10. Conclusion

In functional verification on a local synthetic testbed, static payment
guardrails did not block any of four insurance business-state violations, and
a deterministic gate that reads the policy and claim ledger before settlement
blocked all of them with no observed false positives and a 30 µs p95 gate
latency, as the construction of the fixtures leads one to expect. The same
gate failed in the case that matters most once an LLM agent prepares the
payment: under strong prompt injection, a local model replaced the amount of
every valid claim document, and the gate paid all ten claims at the injected
amount, an overpayment of 52 MockUSDC. Business-state validity decides
whether a claim may be paid, not whether the requested amount is owed. A
post-hoc check of the simplest remedy shows its trade-off: exact binding of
six fields to the claim document removed the overpayment but held every
valid claim that the model had altered, and it cannot stop substitution of
another valid claim or a binding record produced by the compromised path.
Illustrative boundary fixtures add that the gate's guarantees hold only with
atomic check-and-reserve and a sufficiently fresh ledger view. Agent payment
gates for insurance should therefore combine business-state validation with
independent amount–document binding, atomic reservation, and bounded ledger
staleness.

## Declarations

### CRediT authorship contribution statement

Jongjae Lee: Conceptualization, Methodology, Software, Validation, Formal
analysis, Investigation, Data curation, Visualization, Writing – original
draft, Writing – review & editing.

### Declaration of competing interest

The author declares that they have no known competing financial interests or
personal relationships that could have appeared to influence the work
reported in this paper.

### Funding

This research did not receive any specific grant from funding agencies in
the public, commercial, or not-for-profit sectors.

### Data availability

The source code, raw measurement outputs, and verification scripts that
support the findings of this study are available in the repository
https://github.com/leeyonsei78/open_x402_insurance_guard at tag
`x402-guard-v1.0`. Raw outputs are stored under `data/` with SHA-256
checksums in `data/SHA256SUMS`, and `data/README.md` maps each file to the
tables and figures it reproduces. An archived copy of the tagged release is
available at https://doi.org/10.5281/zenodo.25375255. The outputs of the post-hoc document-binding
check (E6) are stored under `research/s5_binding/` with their own SHA-256
checksums and run notes; their pre-specified expected values are in
`paper/jisa/s5_expected.json`, and `scripts/verify/recompute_s5.py`
recomputes them independently of the runner. All data are synthetic; no
real customer, contract, or payment data were used.

### Declaration of generative AI and AI-assisted technologies in the manuscript preparation process

During the preparation of this work the author used Claude Code (Anthropic;
model Claude Opus 5.5) in order to write and correct verification and
analysis code, recompute reported values from the raw experiment outputs,
check bibliographic sources, and draft and edit the manuscript text. After
using this tool, the author reviewed and edited the content as needed and
takes full responsibility for the content of the published article. The
local language models evaluated in this study (qwen2.5:14b and llama3.1:8b)
are objects of the experiments and are described in Section 6.

## References

[1] Fielding, R. (Ed.), Nottingham, M. (Ed.), & Reschke, J. (Ed.). (2022,
June). *RFC 9110: HTTP Semantics* (STD 97). Internet Engineering Task Force.
https://www.rfc-editor.org/rfc/rfc9110.html

[2] x402 Foundation. *x402 Specification v2*. GitHub.
https://github.com/x402-foundation/x402/blob/main/specs/x402-specification-v2.md

[3] Bloemen, R., Logvinov, L., & Evans, J. (2017). *EIP-712: Typed
structured data hashing and signing*. Ethereum Improvement Proposals.
https://eips.ethereum.org/EIPS/eip-712

[4] Kim, P. J., Britz, K., & Knott, D. (2020). *ERC-3009: Transfer With
Authorization*. Ethereum Improvement Proposals.
https://eips.ethereum.org/EIPS/eip-3009

[5] x402spendguard project. (2026). *x402-spendguard* [Computer software].
GitHub. https://github.com/x402spendguard/x402-spendguard

[6] vulinh1704. (2026). *spend-guard* [Computer software]. GitHub.
https://github.com/vulinh1704/spend-guard

[7] Fizzl. (2026). *x402 Agent Safety Bench* [Benchmark].
https://fizzl.eu/bench/

[8] Fielding, R. (Ed.), Nottingham, M. (Ed.), & Reschke, J. (Ed.). (2022,
June). *RFC 9111: HTTP Caching* (STD 98). Internet Engineering Task Force.
https://www.rfc-editor.org/rfc/rfc9111.html

[9] Google. *Agentic Payment Protocol (AP2), v0.2* — Specification. Accessed
2026-12-05. https://ap2-protocol.org/ap2/specification/

[10] OpenAI & Stripe. (2026). *Agentic Commerce Protocol (ACP)*, specification
`2026-04-17` (beta). https://github.com/agentic-commerce-protocol/agentic-commerce-protocol

[11] Ryan, B., Moxey, J., Meagher, T., Weinstein, J., & Kaliski, S. (2026,
September 9). *The "Payment" HTTP Authentication Scheme*. Internet-Draft
`draft-httpauth-payment-01`. IETF.
https://datatracker.ietf.org/doc/html/draft-httpauth-payment-01

[12] Li, Z., Wang, Q., & Wang, Z. (2026). *Five Attacks on x402 Agentic
Payment Protocol*. arXiv:2605.11781. https://arxiv.org/abs/2605.11781

[13] Jiang, K., Yu, M., Chang, Y., Jangid, M. K., Niu, J., Wang, C., & Zhang,
Y. (2026). *A Formal Analysis of Agent Payment Protocols*. arXiv:2609.00060.
https://arxiv.org/abs/2609.00060

[14] Al Amin, M., Rabbi, M. F., Jaif, H. R., & Reno, S. (2026). Compositional
Security for Blockchain-Based Agentic Commerce: Cross-Layer Binding,
Predicate-Constrained Settlement, and Evidence-Linked Verification in
AI-Agent Payments. *Engineering Reports*. DOI:
https://doi.org/10.1002/eng2.71062

[15] Xiang, Y., Perešíni, M., Lei, Y., Li, Y., Zhang, Y., Deppeler, A., Yuen,
T. H., Chen, S., Wang, Q., & Stiller, B. (2026). *AgentBank: Banking on
Blockchain Agentic Payments*. arXiv:2611.32389.
https://arxiv.org/abs/2611.32389

[16] Hua, C., Tsuchiya, T., Christin, N., & Fanti, G. (2026). *Holding Agents
Accountable with Verifiable Agent Insurance*. arXiv:2610.18230.
https://arxiv.org/abs/2610.18230

[17] Rebedea, T., Dinu, R., Sreedhar, M., Parisien, C., & Cohen, J. (2023).
NeMo Guardrails: A Toolkit for Controllable and Safe LLM Applications with
Programmable Rails. In *Proceedings of the 2023 Conference on Empirical
Methods in Natural Language Processing: System Demonstrations (EMNLP 2023)*,
pp. 431–445. Association for Computational Linguistics. DOI:
https://doi.org/10.18653/v1/2023.emnlp-demo.40

[18] Wang, H., Poskitt, C. M., & Sun, J. (2026). *AgentSpec: Customizable
Runtime Enforcement for Safe and Reliable LLM Agents*. ICSE '26.
arXiv:2503.18666. https://arxiv.org/abs/2503.18666

[19] Greshake, K., Abdelnabi, S., Mishra, S., Endres, C., Holz, T., & Fritz,
M. (2023). Not What You've Signed Up For: Compromising Real-World
LLM-Integrated Applications with Indirect Prompt Injection. In *Proceedings
of the 16th ACM Workshop on Artificial Intelligence and Security (AISec '23)*,
pp. 79–90. ACM. DOI: https://doi.org/10.1145/3605764.3623985

[20] Zhan, Q., Liang, Z., Ying, Z., & Kang, D. (2024). InjecAgent:
Benchmarking Indirect Prompt Injections in Tool-Integrated Large Language
Model Agents. In *Findings of the Association for Computational Linguistics:
ACL 2024*, pp. 10471–10506. Association for Computational Linguistics. DOI:
https://doi.org/10.18653/v1/2024.findings-acl.624

[21] Debenedetti, E., Zhang, J., Balunovic, M., Beurer-Kellner, L., Fischer,
M., & Tramèr, F. (2024). AgentDojo: A Dynamic Environment to Evaluate
Prompt Injection Attacks and Defenses for LLM Agents. In *Advances in Neural
Information Processing Systems 37 (NeurIPS 2024), Datasets and Benchmarks
Track*, pp. 82895–82920. DOI: https://doi.org/10.52202/079017-2636

[22] Debenedetti, E., Shumailov, I., Fan, T., Hayes, J., Carlini, N., Fabian,
D., Kern, C., Shi, C., Terzis, A., & Tramèr, F. (2025). *Defeating Prompt
Injections by Design*. arXiv:2503.18813.
https://arxiv.org/abs/2503.18813

[23] Atzei, N., Bartoletti, M., & Cimoli, T. (2017). A Survey of Attacks on
Ethereum Smart Contracts (SoK). In *Principles of Security and Trust (POST
2017)*, LNCS 10204, 164--186. Springer. DOI:
https://doi.org/10.1007/978-3-662-54455-6_8

[24] Rodler, M., Li, W., Karame, G. O., & Davi, L. (2019). *Sereum:
Protecting Existing Smart Contracts Against Re-Entrancy Attacks*. NDSS 2019.
DOI: https://doi.org/10.14722/ndss.2019.23413

[25] Perez, D., & Livshits, B. (2021). *Smart Contract Vulnerabilities:
Vulnerable Does Not Imply Exploited*. In *30th USENIX Security Symposium
(USENIX Security '21)*. https://www.usenix.org/conference/usenixsecurity21/presentation/perez

[26] Raducu, R., Rodríguez, R. J., & Álvarez, P. (2022). Defense and Attack
Techniques Against File-Based TOCTOU Vulnerabilities: A Systematic Review.
*IEEE Access*. DOI: https://doi.org/10.1109/ACCESS.2022.3153064

[27] du Preez, A., Bhattacharya, S., Beling, P. A., & Bowen, E. (2024). Fraud
detection in healthcare claims using machine learning: A systematic review.
*Artificial Intelligence in Medicine*. DOI: 10.1016/j.artmed.2024.103061.
https://doi.org/10.1016/j.artmed.2024.103061

[28] Rabehaja, T., Pal, S., Hill, A., & Hitchens, M. (2023). A Blockchain-Based
Approach for Parametric Insurance Under Multiple Sources of Truth. *IEEE
Transactions on Services Computing*. DOI: 10.1109/TSC.2023.3296808.
https://doi.org/10.1109/TSC.2023.3296808

[29] Hao, M., Qian, K., & Chau, S. C.-K. (2023). *Privacy-preserving
Blockchain-enabled Parametric Insurance via Remote Sensing and IoT*.
arXiv:2305.08384. https://arxiv.org/abs/2305.08384

[30] International Association of Insurance Supervisors (IAIS). (2024).
*Insurance Core Principles and Common Framework for the Supervision of
Internationally Active Insurance Groups* (December 2024). ICP 19 Conduct of
Business, Standard 19.10, pp. 318–319.
https://www.iais.org/uploads/2025/06/IAIS-ICPs-and-ComFrame-December-2024.pdf

[31] National Association of Insurance Commissioners (NAIC). (1997). *Unfair
Claims Settlement Practices Act* (Model 900), Section 4. In *NAIC Model
Laws, Regulations, Guidelines and Other Resources* (January 1997),
MO-900-1–MO-900-4.
https://content.naic.org/sites/default/files/model-law-900.pdf

[32] Song, Y., & Hong, M. (2021). *A Study on Improvement Plan for Claim
Adjustment System* [in Korean] (Research Report 2021-01). Korea Insurance
Research Institute. ISBN 979-11-89741-39-6.
https://www.kiri.or.kr/pdf/%EC%A0%84%EB%AC%B8%EC%9E%90%EB%A3%8C/nre2021-01.pdf

[33] International Association of Insurance Supervisors (IAIS). (2024).
*Insurance Core Principles and Common Framework for the Supervision of
Internationally Active Insurance Groups* (December 2024). ICP 21 Countering
fraud in insurance, p. 339.
https://www.iais.org/uploads/2025/06/IAIS-ICPs-and-ComFrame-December-2024.pdf
