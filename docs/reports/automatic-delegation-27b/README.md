# Mac Studio automatic delegation

Codex selects an exact task under the [routing instructions](../../../AGENTS.md).
The [router](../../../scripts/local_agent/delegate.py) validates the recorded 27B qualification and dispatches through the C++23 client.
Only an independent host check and an explicit Codex approval permit a proposal.
The active orchestrator owns all edits and integration decisions.

## Live checks

| Task | Outcome | Local tokens | Review tokens |
| --- | --- | ---: | ---: |
| [Range predicate](implementation.json) | Accepted | 138 | 12,708 |
| [Compliance correction](correction.json) | Accepted | 128 | 12,705 |
| [Unit assertions](tests.json) | Accepted | 213 | 12,787 |
| [Evidence rows](evidence-01.json) | Accepted after rubric revision | 203 | 12,642 |
| [Doxygen draft](review-01.json) | Accepted | 220 | 12,792 |

The five successful calls used 902 local tokens and 63,634 cloud tokens for independent review.
Fresh Codex sessions count cached input. The original qualification used cloud review only for Doxygen.
Do not apply the original savings estimate to this routing policy.

The [initial evidence trial](initial-evidence.json) returned no proposal after two unsuccessful reviews.
We separated the classification rubric from the generation instructions and repeated the live trial.
The initial trial used another 203 local tokens and 38,185 cloud tokens.
The [outage trial](fallback.json) used a closed loopback port in place of the Mac connection.
Codex generated a replacement from the original prompt. A separate Codex reviewer approved it.
That trial used another 25,342 cloud tokens. The Mac service stayed online.

All inputs came from the public qualification fixtures.
The [operating guide](../../../data/local-agent/v1/README.md) covers limits, fallback and offline operation.

A [structured input check](structured.json) matched the range contract from standard input after the endpoint check changed.
This additional check used 138 local tokens and 12,718 cloud tokens.
The router now checks the endpoint against the pinned qualification record.
The private network service still uses plain HTTP.
