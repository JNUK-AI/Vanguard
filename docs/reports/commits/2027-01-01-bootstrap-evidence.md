# Bootstrap object evidence

## Executive summary

Vanguard validates individual compiler objects against source dependencies and the build context.
Centurion uses the evidence to reduce repeated compilation. It still links both stages and checks the fixed point.

## Architecture and analysis

The receipt binds the source, compiler context, dependency hashes and object bytes.
New input names invalidate the context. Unknown dependencies prevent publication.
The runner publishes evidence after the smoke tests and fixed point pass.

```mermaid
flowchart LR
    A[Read receipt] --> B{Inputs and bytes match?}
    B -->|Yes| C[Restore object]
    B -->|No| D[Compile source]
    C --> E[Link stage]
    D --> E
```

## Quantitative results

The local Centurion benchmark reused 155 objects in each standard stage.
The coverage build compiled every source with its instrumented compiler.

```mermaid
pie title Warm standard stage
    "Reused" : 155
    "Compiled" : 11
```

$$
R = 155 / 166 = 0.9337
$$

## Verification evidence

The integration tests exercise changes to source files, dependencies, context and stored bytes.
The consumer test changes a macro-only header and checks that only its consumer rebuilds.
Both benchmark runs passed all fourteen gates before integration with the upstream proof and host build caches.
Only trusted local inputs can populate this cache.
