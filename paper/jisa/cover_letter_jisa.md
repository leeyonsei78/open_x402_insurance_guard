December 17, 2026

The Editor-in-Chief
Journal of Information Security and Applications

Dear Editor,

I am pleased to submit the manuscript entitled "Business-State Validation Is Necessary but Not Sufficient: Securing x402 AI-Agent Insurance Payments" for consideration as a research article in the Journal of Information Security and Applications.

AI agents can now pay through HTTP 402 flows such as x402 by signing EIP-712/EIP-3009 authorizations. A payment can therefore be valid at the protocol level, signed correctly, sent to an allowlisted recipient and within the amount limit, while being invalid under the insurer's policy and claim state. The manuscript studies a deterministic business-state gate that re-reads the policy and claim ledger before settlement, and treats the large language model that prepares the payment as part of the threat model rather than as a defence.

The main findings are:

- In functional verification over 4,000 invalid and 1,000 valid requests per arm, static amount, allowlist and prompt-injection guardrails blocked 0% of four insurance business-state violations, while the gate blocked 100% with no observed false positives and a 30 µs p95 latency. The manuscript states that this split is expected by construction.
- The key negative result: under injection stress, a local 8B model replaced the amount of all 10 valid claims, and the gate paid them, overpaying 52 MockUSDC, because business-state validity does not establish that the amount matches the document.
- A post-hoc six-field document-binding check removed this overpayment and blocked incident-date and diagnosis-code tampering, but held all 10 valid claims and cannot detect substitution of another valid claim.
- From these results the manuscript derives three design requirements for agent payment gates: independent amount–document binding, atomic check-and-reserve, and bounded ledger staleness.

I believe the work fits the journal's scope in applied security of payment and authorization systems, runtime policy enforcement, and the security of AI-agent applications. The study is local and synthetic, and the manuscript states its limits. All code, raw outputs, SHA-256 checksums and recomputation scripts are publicly available, with an archived release at https://doi.org/10.5281/zenodo.25375255.

This manuscript is original, has not been published, and is not under consideration for publication elsewhere. I am the sole author. The work received no specific funding, and I have no competing interests to declare. The use of generative AI tools is disclosed in the manuscript's declarations.

Thank you for considering this submission.

Sincerely,

Jongjae Lee
Independent Researcher, Seoul, Republic of Korea
ORCID: 0009-0001-2693-1482
Email: privat@naver.com
