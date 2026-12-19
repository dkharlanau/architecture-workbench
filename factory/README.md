# Technology engineering workflow

This is a workflow for the existing DevFactory or a coding agent, not a second execution engine or autonomous scheduler.

1. Discover a candidate from official documentation, release notes and enterprise use cases.
2. Compare alternatives, license, maintenance, local resource needs and relevance to integration architecture.
3. Propose one bounded backlog item with a synthetic scenario and acceptance checks.
4. Build an isolated runnable demo, pin dependencies, document start/stop/reset and expected results.
5. Execute checks, capture versions and results, and record blocked checks honestly.
6. Review security, portability and architecture trade-offs. Publish through normal repository review.
7. Ask the learner to run, modify, diagnose and explain the demo independently.

Never use client data, production credentials or paid services without approval. Prefer loopback bindings and explicit cleanup. Do not infer human mastery from agent-generated artifacts. Maintain existing catalog and validators; extend schemas only when necessary.
