# Mac Studio 27B Doxygen requalification

On 2026-12-28, Qwen3.8-27B GSQ-RCO qualified for `review-01` with the revised corpus.
This approval covers the exact `needsReview` declaration and `DEMO-001` binding.
The [operator profile](../../../data/local-agent/v1/mac-studio-27b.json) records the previously supplied settings.
The live endpoint confirmed the model identifier. It does not expose all operator settings.

## Results

| Measure | Cloud | Mac with Codex review |
| --- | ---: | ---: |
| First-pass deliveries | 3/3 | 3/3 |
| Cloud tokens | 76,746 | 38,475 |
| Independent review tokens | 38,482 | 38,475 |
| Local tokens | 0 | 660 |
| Summed delivery time (ms) | 34,643 | 33,911 |

The paired deliveries saved 38,271 cloud tokens (49.87%). Counts include cached input.
Each structurally valid draft received a separate read-only Codex review without provider labels.
All six drafts passed. No delivery required fallback.
The [ledger](la05/deliveries.jsonl) and [metrics](la05/metrics.json) cover the benchmark only.

The three [fresh drafts](la06/replay.json) matched independently approved text exactly.
The reviewer checked positive and negative controls and isolated previews. Checkout fingerprints matched.
The [offline run](la06/offline.json) exposed only loopback, blocked model access and passed all 11 test categories without waivers.
The [decision](la06/qualification.json) excludes other tasks. Keep evidence classification on Herald.

## Method

The [scoped runner](qualify.py.txt) used the existing LA-05 schedule and LA-06 checks for Doxygen only.
It used the same isolated checkout and dispatcher as the [Herald run](../la06-herald-q4/README.md).
The Mac request retained the plain mode and disabled thinking. The benchmark used three pairs with alternating order.
The assistant proposed text only. Codex retains integration authority.
