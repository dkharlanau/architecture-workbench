---
name: access-policy-review
description: Review who can perform a business action across a service boundary. Use when a valid token or a trusted connection may still leave the caller, resource, or permitted state change unclear.
---

# Who may make the change?

Start with one action on one resource. Name the system that owns its
state. Ask which identity it needs to recognise, including any distinction
between the service, a human acting through it and the immediate network
peer. Use synthetic examples. Keep credentials, raw tokens and keys out
of the review.

Draw the path to the saved effect. Mark each TLS termination point,
who issues the access token, which party checks it, and where the final
permission decision happens. For each claim, record the trusted source
and the consequence of missing evidence.

- Check which peer the transport authenticates. If a gateway terminates
  TLS, explain how the resource service learns the original identity.
- Identify the token format and validation contract. For a signed JWT,
  check its intended use, issuer, audience, time window and trusted key
  policy. For a sender-bound token identify the proof the recipient checks.
- Compare the requested action with the grant and the resource owner's
  rules. Test the same caller on a different resource and in a different
  state. Look for a state check at the write itself.
- Compare the current system's standard permissions with any extra policy.
  Name the owner who can approve exceptions and change the mapping.

Deliver a short decision table with caller, action, resource, evidence,
first failed check and expected saved effect. Include an allowed case,
a denial for each role and a repeated request. Separate measured results
from predictions. If an identity handoff is unclear, flag the evidence
needed before recommending access.

For a lesson, open [LAB-011](../../labs/order-access/README.md) and run
`python3 tools/workbench.py demo access`. Ask why Sales with both scopes
cannot release R17. Change one condition and check the stored result.
The separate local TLS test uses disposable credentials. Neither exercise
changes an actual permission or releases a real order.
