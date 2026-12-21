---
name: alert-review
description: Review an overdue-work alert when polling starts late, a monitor restarts, or a missing acknowledgement leaves the outcome unclear. Use for a deadline, incident identity, recovery evidence and operator handoff.
---

# What does the clock measure?

Start with one unfinished business action. State the promise in the owner's
words. Identify the durable fact that starts the clock, the evidence that
stops it and the person who can safely investigate. Label missing inputs
as unknown. Use synthetic IDs and times.

Build a timeline with the event time, first observation, restart, deadline,
first scan at or after the deadline, alert opening and confirmed recovery.
Keep notification delivery and human acknowledgement separate. Compare
the recorded deadline with the opening time. If the start is unknown, state
what the observation gives as a lower bound and which assumption it needs.

Test the proposed rule against these changes.

1. Restart just before the deadline. Repeat the first overdue scan with
   two workers. Check the saved incident count and the original start.
2. Start monitoring after the deadline. Name the evidence for any claim
   about earlier work. Check how a broken monitor itself becomes visible.
3. Lose the reply after the receiver saves the effect. Identify a safe
   read by ID before proposing a retry. Require positive evidence to clear.
4. Ask whether the same business key can start a second episode. If it
   can, identify a revision or occurrence key and a retention boundary.

For a local rehearsal use [the order watch](../../labs/order-confirmation/ALERTS.md)
and run `python3 tools/workbench.py demo alerts`. Compare the late and
offline schedules. For an agent call, try the [hook exercise](../../labs/ai-observability/README.md).
A missing result can reflect lost telemetry. Ask which independent system
can confirm the effect. Leave live telemetry and paging settings untouched.

Return a short rule, a timeline, an incident key, a repeat test and a
handoff. Include the first safe operator action, a condition for escalation
and a claim the available evidence cannot support.
