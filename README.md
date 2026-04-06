# CAMEO: Constraint-Aware Messaging Environment Optimization

## What This Project Is

CAMEO is a hackathon project for simplifying large, messy IBM MQ environments into a cleaner target-state architecture that is easier to operate, easier to provision automatically, and easier to explain to judges and enterprise reviewers.

The problem statement gives a very important constraint:

- every application must connect to exactly one queue manager

That means this is not just a reporting problem. It is a constrained redesign problem.

So instead of building only:
- dashboards
- rule-based cleanup scripts
- plain LLM recommendations

we built the project as a constrained optimization pipeline.

That choice is the core of the project.

## Why We Built It This Way

Most teams will likely do one of these two things:

1. Build a rule engine that says "if producer and consumer are here, connect them like this"
2. Ask an LLM to inspect the topology and suggest a cleaner design

Both approaches have weaknesses.

Rule engines are easy to build, but they usually become brittle when the inventory is noisy, incomplete, or contradictory. Enterprise MQ data is almost never perfectly clean.

Pure LLM-driven topology design is attractive for demos, but it is weak for enterprise architecture because:
- it may hallucinate structure not supported by the data
- it is hard to prove correctness
- it is hard to guarantee hard constraints
- it is hard to justify every topology decision mathematically

We therefore made a deliberate architectural choice:

- use math and deterministic logic for the actual topology decisions
- use the LLM only as a controlled metadata enrichment and explanation layer

This gives us the best of both worlds:
- rigor
- explainability
- adaptability to messy enterprise data

## Main Design Principle

We treat the MQ environment as a graph transformation problem.

The as-is enterprise environment is modeled as a graph where:
- applications are entities
- queues are entities
- queue managers are entities
- producer-consumer relationships are edges
- queue ownership and remote routing information are edges

Then we transform that graph into a cleaner target graph that satisfies all constraints and reduces complexity.

Why graph modeling?

Because MQ topology is fundamentally about connectivity, ownership, and routing.

If you model it as separate tables only, you lose the global structure.

If you model it as a graph, you can directly reason about:
- fragmentation
- reachability
- unnecessary routing
- fan-out
- density
- simplification

That is why graph thinking is the right abstraction here.

## The Exact Algorithm

The current implementation follows five stages.

### 1. Ingest and normalize the raw inventory

Relevant code:
- [io.py](/home/preyanshu/hack_wells/src/mq_optimizer/io.py)
- [normalize.py](/home/preyanshu/hack_wells/src/mq_optimizer/normalize.py)

What happens:
- read the input CSV
- map the important columns into a structured `FlowRecord`
- normalize messy text fields
- preserve raw row data for future extensions

Why this step exists:

Real enterprise inventories are inconsistent.

The same application may appear with:
- different display names
- abbreviations
- noisy role labels
- different neighborhoods
- inconsistent queue names

If we optimize directly on noisy raw text, then the optimizer is solving the wrong problem.

So we first create a more stable representation of the inventory.

Why we chose a lightweight deterministic normalizer first:

- it is fast
- it is reproducible
- it creates a strong baseline
- it gives us a clean place to later plug in LLM enrichment

In other words, normalization is not just preprocessing. It is necessary to prevent garbage-in, garbage-out optimization.

### 2. Build application-level entities

Relevant code:
- [optimizer.py](/home/preyanshu/hack_wells/src/mq_optimizer/optimizer.py#L10)

What happens:
- rows are grouped into applications
- for each application we accumulate:
  - observed queue managers
  - neighborhoods
  - line of business
  - classification
  - PCI flags
  - producer count
  - consumer count

Why this step exists:

The problem statement cares about one queue manager per application.

That means the real decision unit is not the queue row. It is the application.

So we intentionally lift the model from row-level data to app-level structure.

Why this choice matters:

If you optimize per queue row, you may accidentally produce many local decisions that look valid individually but violate the enterprise rule globally.

By aggregating first at the application level, we align the algorithm with the actual constraint being judged.

### 3. Infer producer-consumer demand edges

Relevant code:
- [optimizer.py](/home/preyanshu/hack_wells/src/mq_optimizer/optimizer.py#L39)

What happens:
- identify which applications act as producers on a queue
- identify which applications act as consumers on the same queue
- create a demand edge from producer app to consumer app
- assign a simple weight based on observed evidence

This converts the raw inventory into a flow graph.

Why this step exists:

You cannot simplify topology well unless you know what communication demand actually exists.

Queue managers are not the goal.
Communication support is the goal.

So before we assign applications to queue managers, we recover who needs to talk to whom.

Why we chose demand inference before assignment:

Because assignment without communication awareness becomes arbitrary.

The optimizer should know:
- which apps exchange data
- how much evidence supports that exchange
- whether co-locating them on the same queue manager reduces routing cost

This is the key bridge between inventory analysis and topology design.

### 4. Assign exactly one queue manager to each application

Relevant code:
- [optimizer.py](/home/preyanshu/hack_wells/src/mq_optimizer/optimizer.py#L79)

This is the heart of the project.

What happens:
- each application gets a set of candidate queue managers
- candidates include:
  - queue managers already observed for that app
  - a fallback synthetic queue manager if needed
- each candidate is scored
- the lowest-cost candidate is chosen

The current score uses:
- inbound demand
- outbound demand
- neighborhood completeness
- line-of-business completeness
- observed queue manager reuse
- dispersion penalty when an app was spread across many queue managers

Why this step exists:

The hackathon problem imposes a hard rule:
- exactly one queue manager per application

This is not optional and not a soft preference.

So the algorithm must force a single ownership decision.

Why we chose weighted scoring instead of a giant hardcoded ruleset:

- it is easier to explain
- it is easier to tune
- it can later be upgraded into a formal optimization model
- it behaves like an optimization objective, which is much closer to a research-style solution

Why we favor reuse of observed queue managers:

Because enterprise realism matters.

A theoretical optimum that completely ignores the existing environment may look elegant but be useless operationally.

By preferring already observed queue managers when reasonable, we reduce:
- migration risk
- operational surprise
- unnecessary replatforming

Why we penalize dispersion:

An application spread across many queue managers is exactly the kind of fragmentation the problem wants to remove.

So we reward consolidation by design.

Why this is a good hackathon choice:

This stage is simple enough to implement quickly, but strong enough to present as the first approximation of a formal constrained assignment problem.

Later, this exact stage can be upgraded into:
- mixed-integer programming
- min-cost flow
- Lagrangian relaxation

So the current version is not a throwaway heuristic. It is a practical version of a stronger mathematical model.

### 5. Synthesize the target inter-QM channel set

Relevant code:
- [optimizer.py](/home/preyanshu/hack_wells/src/mq_optimizer/optimizer.py#L135)

What happens:
- after app-to-QM assignment, every producer-consumer demand edge induces either:
  - no inter-QM traffic if both apps are on the same QM
  - an inter-QM demand if they are on different QMs
- these induced demands are aggregated
- only the required sender/receiver channel pairs are created

Why this step exists:

Channels are one of the biggest drivers of topology complexity.

If you create too many channels:
- topology becomes hard to operate
- change management becomes painful
- failure analysis becomes harder
- the environment becomes brittle

So instead of blindly connecting everything, we synthesize only the channels that are justified by actual induced demand.

Why we chose sparse channel synthesis:

Because simplification is one of the judging criteria.

The target-state should not just be valid. It should be measurably simpler.

Why we intentionally avoid creating channels for same-QM flows:

Because if producer and consumer are already on the same queue manager, adding transmission queues and channels would be unnecessary complexity.

This is a very important design principle:

never create infrastructure that does not buy you needed reachability.

### 6. Build a formal complexity score

Relevant code:
- [complexity.py](/home/preyanshu/hack_wells/src/mq_optimizer/complexity.py)

The project computes a composite complexity index using:
- number of channel edges
- average hop burden
- graph density
- maximum fan-out
- ownership fragmentation

Why this step exists:

The problem statement explicitly asks teams to define and apply a quantitative complexity metric.

That means "our architecture looks cleaner" is not enough.

We need a measurable before-vs-after story.

Why we chose a composite score instead of a single metric:

Because no single metric captures MQ complexity well.

For example:
- fewer channels is good, but not if hop count explodes
- low density is good, but not if one QM becomes an operational bottleneck
- low fragmentation is good, but not if security boundaries are violated

So complexity must be multi-factor.

This is an important judging argument:

we are not optimizing one cosmetic number, we are optimizing structural simplicity.

### 7. Export automation-ready artifacts

Relevant code:
- [cli.py](/home/preyanshu/hack_wells/src/mq_optimizer/cli.py)

The system exports:
- `target_topology.csv`
- `complexity_report.json`
- `explanations.json`
- `target_graph.dot`
- `topology_summary.md`
- `migration_plan.md`

Why this step exists:

The problem does not ask only for analysis. It asks for a target-state suitable for automation.

So we intentionally produce structured output files, not just console logs or charts.

Why this is important:

If the judges ask "how would this actually be provisioned?", the answer is already in the artifact design.

## Where the LLM Fits

Relevant code:
- [llm_enrichment.py](/home/preyanshu/hack_wells/src/mq_optimizer/llm_enrichment.py)

The LLM is not used to make the final topology decision.

That choice is deliberate.

The LLM is used only for:
- metadata normalization
- canonical naming
- business-domain inference
- risk-level inference
- optional soft queue-manager hints
- natural-language reasoning

Why we restricted the LLM to this role:

Because LLMs are good at handling messy language and weakly structured data.

LLMs are not good at being the final authority for hard enterprise constraints.

So we let the LLM do the part it is best at:
- interpreting messy text

and we let the deterministic optimizer do the part it is best at:
- making constrained structural decisions

This separation is one of the strongest architectural choices in the project.

It lets us say:

- the math decides
- the LLM enriches and explains

That is exactly the right balance for a high-stakes enterprise design problem.

## Why We Added a Mock LLM

Relevant code:
- [llm_enrichment.py](/home/preyanshu/hack_wells/src/mq_optimizer/llm_enrichment.py)

Right now the repository includes a mock LLM function and real prompt templates.

Why?

Because during the hackathon we need:
- a stable local pipeline
- deterministic testing
- a clean interface for later Gemini integration

The mock LLM gives us:
- the same JSON shape we expect from a real model
- testable behavior
- a ready-made prompt contract

This means we can later replace only the function call layer, not the whole architecture.

That is why the mock is the right engineering choice at this stage.

## Why This Project Is Math-Heavy Even Though The Current Code Is Practical

The current implementation is intentionally lightweight so it can run immediately.

But the structure of the project is already aligned with a more research-heavy formulation:

- app-to-QM assignment is a constrained optimization problem
- channel synthesis is a sparse graph design problem
- complexity scoring is a structural objective function
- LLM enrichment produces soft features, not hard decisions

This is important.

We did not build a toy script and then attach math language afterward.

We built a pipeline whose pieces naturally map to stronger formulations.

That means the project can be presented in two layers:

1. practical implementation layer
2. formal mathematical layer

This is exactly what you want in a hackathon:
- real code that runs now
- a deeper algorithm story that sounds research-grade

## Formal View Of The Optimization

At a high level, the project minimizes:

```text
Total Cost =
communication cost
+ channel cost
+ routing complexity cost
+ fragmentation cost
+ risk penalty
```

Subject to:

- exactly one queue manager per application
- producers write locally
- consumers read locally
- inter-QM communication uses sender/receiver channel pairs
- only demanded connectivity is created

Why this formal view matters:

It proves that the project is not random heuristics.

Each engineering step is an approximation to a principled objective.

## Quick Start

Run the base deterministic pipeline:

```bash
python3 -m src.mq_optimizer.cli \
  --input sample_inputs/sample_mq_inventory.csv \
  --output-dir artifacts/output \
  --docs-dir artifacts/docs
```

Run the pipeline with mock LLM enrichment artifacts:

```bash
python3 -m src.mq_optimizer.cli \
  --input sample_inputs/sample_mq_inventory.csv \
  --output-dir artifacts/output \
  --docs-dir artifacts/docs \
  --with-mock-llm
```

## Project Structure

- `src/mq_optimizer/`: core package
- `sample_inputs/`: sample CSV for demo
- `artifacts/output/`: machine-readable generated outputs
- `artifacts/docs/`: human-readable generated outputs
- `tests/`: smoke tests

## Input Fields Currently Used

The current starter consumes these fields when present:

- `Discrete Queue Name`
- `ProducerName`
- `ConsumerName`
- `Primary App Full Name`
- `PrimaryAppDisp`
- `PrimaryAppRole`
- `queue_manager_name`
- `app_id`
- `Primary Neighborhood`
- `Neighborhood`
- `line_of_business`
- `Primary Data Classification`
- `PCI`
- `Enterprise Critical Payment App`
- `remote_q_mgr_name`
- `remote_q_name`
- `xmit_q_name`

Additional input columns are preserved in raw row payloads for future extensions.

## Output Files

- `target_topology.csv`: target-state rows for provisioning and review
- `complexity_report.json`: as-is versus target metrics
- `explanations.json`: assignment and routing rationale
- `data_quality_report.json`: missing fields, contradictions, and input confidence
- `policy_violations.json`: hard and soft guardrail results
- `decision_trace.json`: assignment score breakdowns and routing decisions
- `target_graph.dot`: Graphviz topology visualization input
- `topology_summary.md`: human-readable summary
- `migration_plan.md`: phased migration notes
- `judge_notes.md`: short judge-facing explanation of production readiness decisions
- `assumptions.md`: explicit design assumptions
- `migration_risks.md`: key migration and operational risks
- `regression_test_plan.md`: regression coverage expectations
- `rollback_plan.md`: rollback approach for phased cutover
- `llm_enrichment.json`: mock LLM outputs
- `llm_prompt_library.json`: Gemini-ready prompt pack

## What To Say In The Demo

If you need one clean sentence:

"We modeled MQ simplification as a constrained graph optimization problem where the optimizer enforces one queue manager per application, synthesizes only necessary inter-QM channels, and proves simplification with a formal complexity index, while the LLM is used only to normalize messy metadata and explain decisions."

That sentence captures both the algorithm and the reason behind it.

## Research Papers And References That Informed The Design

This project is not a direct implementation of a single paper.

It is a practical enterprise adaptation inspired by a few well-known ideas from graph theory, clustering, and network optimization.

### 1. Spectral clustering and graph partitioning

- Ulrike von Luxburg, *A Tutorial on Spectral Clustering* (2007)
  - Link: https://is.mpg.de/publications/4488
  - Why it matters here:
    - Our topology problem is naturally a graph partitioning problem.
    - We want tightly related application groups to stay close and weakly related groups to separate.
    - This is exactly the kind of intuition spectral methods are good at formalizing.

- Jianbo Shi and Jitendra Malik, *Normalized Cuts and Image Segmentation* (1997)
  - Link: https://people.eecs.berkeley.edu/~malik/papers/shi-malik97.pdf
  - Why it matters here:
    - Even though the paper is from vision, the core idea is broader:
    - partition a graph by minimizing bad cross-boundary cuts while preserving strong internal association.
    - That maps very well to MQ simplification because unnecessary cross-QM communication is exactly the kind of cut cost we want to minimize.

### 2. Minimum-cost flow and network optimization

- Dimitri P. Bertsekas, *Network Optimization: Continuous and Discrete Models*
  - Link: https://web.mit.edu/dimitrib/www/LNets_Full_Book.pdf
  - Why it matters here:
    - Our assignment and routing logic is inspired by the idea that network design choices should be modeled as costed flow decisions, not ad hoc rules.
    - This reference is important because it gives the mathematical language behind moving from local heuristics to globally justified optimization.

- MIT OpenCourseWare, *Network Optimization, Minimum Cost Flow: Basic Algorithms*
  - Link: https://ocw.mit.edu/courses/15-082j-network-optimization-fall-2010/resources/mit15_082jf10_lec13/
  - Why it matters here:
    - This is a practical reference for how minimum-cost flow problems are framed and solved.
    - It supports the direction of upgrading the current scoring-based approach into a stricter optimization model.

### 3. Network design and Steiner-style sparsification

- Anupam Gupta, *Approximation Algorithms for Network Design: A Survey*
  - Link: https://www.cs.cmu.edu/~anupamg/papers/network-survey.pdf
  - Why it matters here:
    - Our sparse channel synthesis step is inspired by network design problems where we want to preserve needed connectivity without building a dense graph.
    - The survey also highlights why directed network design variants are harder, which supports our choice to use a practical sparse construction first and a more formal Steiner-style upgrade later.

### How these references influence our project specifically

They influence the project in three concrete ways:

- graph partitioning thinking explains why application placement should minimize unnecessary cross-boundary traffic
- minimum-cost flow thinking explains why assignment should be treated as an optimization objective rather than a rules checklist
- Steiner and network-design thinking explains why the target inter-QM connectivity should be sparse and demand-driven instead of mesh-like

In short:

the project is research-inspired, but engineered for hackathon execution.

## Strengths

### 1. Hard constraints are respected by design

This is the biggest strength.

We did not build a loose recommendation system.

We built the pipeline so that the core enterprise constraint:

- one queue manager per application

is part of the topology generation logic itself.

Why this is strong:

- it makes the output defensible
- it reduces the risk of invalid target-state proposals
- it matches the judging criteria directly

### 2. The system is both explainable and extensible

The current implementation is simple enough to understand end to end, but structured so it can grow into a stronger research-grade optimizer.

Why this is strong:

- judges can understand it
- engineers can implement it
- the same structure can later absorb better clustering, better optimization, and better LLM enrichment

This is important because many hackathon solutions are either:
- easy to demo but mathematically weak
- mathematically impressive but too incomplete to run

This project tries to avoid both failure modes.

## Weaknesses

### 1. The current optimizer is still a practical approximation, not the full formal optimum

Right now, the app-to-QM assignment uses a weighted scoring approach.

That is good for speed and clarity, but it is still weaker than:
- full mixed-integer optimization
- multicommodity flow
- a more explicit constrained network design solver

Why this matters:

If the final dataset is large and highly ambiguous, a more formal optimization model may outperform the current heuristic.

### 2. Data quality can still limit the quality of the target topology

This project can reason only from the supplied inventory.

If the input data is incomplete, contradictory, or missing operational context, then even a strong algorithm may produce a target design that is mathematically neat but operationally incomplete.

Why this matters:

Enterprise topology optimization is only as strong as the evidence it receives.

That is exactly why we separated:
- LLM enrichment for messy metadata
- deterministic optimization for final decisions

But even with that separation, weak input data remains a real limitation.
