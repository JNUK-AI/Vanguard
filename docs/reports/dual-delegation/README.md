# Automatic delegation checks

On 2026-12-28 the [router](../../../scripts/local_agent/delegate.py) selected the following services for exact synthetic tasks.
The [receipts](checks.json) include timing, usage and proposal digests. They exclude rejected proposals.

| Task | Service | Dispatch (ms) | Result |
| --- | --- | ---: | --- |
| Named evidence | Herald | 3,409 | Accepted |
| Boolean assertions | Herald | 2,316 | Accepted |
| Range check | Mac Studio | 2,712 | Accepted |
| Doxygen | Mac Studio | 8,033 | Accepted |
| Compliance correction | Mac Studio | 3,170 | Both reviews rejected the proposals |

A simulated connection error on the range task triggered a fresh Codex generation and independent Codex review.
The host accepted that answer. The test did not repeat the local request.

## Correction review

The original review rejected the Mac proposal and Codex fallback. The router returned no proposal.
The original rubric also rejected the known-good reference.
The revised rubric supplies the surrounding type declaration context and requires preservation of the global function.
A fresh Codex review accepted the reference and rejected the namespace-changing control.
All three [previous Mac trials](../la06-mac-studio-27b/coding/replay.json) contained the exact reference text.
The router accepted a replay of one recorded trial with the matching independent verdict.
This check used no further live correction dispatch.

## Scope

The [Doxygen report](../la06-mac-doxygen-27b/README.md) covers the new corpus.
The [Herald report](../la06-herald-q4/README.md) covers named evidence and assertions.
The [Mac report](../la06-mac-studio-27b/README.md) covers range checks and compliance corrections.
The two Phase 1 fixture contracts retain their existing Mac approval. This run checked their eligibility offline.
The router requires Codex review for every structurally valid proposal. Include that extra cost when estimating operational savings.
