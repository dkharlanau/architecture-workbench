# When should retries stop?

**LAB-007 · Service operator · Offline simulation**

A packing service is down for five seconds. Three valid orders must be on
its task list by second eight. Operations asks you to keep the whole batch
within ten calls. A fourth order, D, requests zero boxes.

**Make a prediction.** You can try once, retry every second, use three
attempts per order, or pause the whole queue after two temporary failures.
Which option meets both targets? What should happen to D?

## Try it in three minutes

From the repository root, run the first command for a terminal comparison.
For a group exercise, run the second command and open
`.workbench/retries.html`. Choose a policy before showing the results.

```sh
python3 tools/workbench.py demo retries
python3 tools/workbench.py cycle
```

1. **Make the call.** Ask a colleague to pick a policy and defend it with
   two numbers. The deadline includes second eight. Ten calls is a target.
   The simulator keeps counting when a policy exceeds it.
2. **Inspect the evidence.** Select a row in the results. Open **Inspect
   every request**. Find the first saved task, the last saved task and
   the single rejection of D. A zero in the timeline means nobody called.
3. **Change the deadline.** Choose **Rush order**. The service returns at
   second one and the deadline is second two. Predict again. Then try
   **Long outage** and name the person who should receive unfinished work.

The workshop replays four Python runs saved in `.workbench/retries.json`.
The CLI accepts whole seconds from 0 to 60. Use the same inputs to repeat
a run. Neither path calls a network service or needs an API key.

```sh
python3 tools/workbench.py demo retries --outage 1 --deadline 2
python3 tools/workbench.py demo retries --outage 9 --deadline 8 --json
python3 -m unittest discover -s labs/retry-policy -v
```

## Follow one order

All orders arrive at second zero. The worker checks D first, then A, B and
C in order. Each call gets a reply within the same virtual second. Input
validation stays available during the packing outage.

```text
Worker          Input check         Packing service          Task list
  D (0 boxes) ──► invalid ─────────► order owner corrects D
  A (2 boxes) ──► valid ───────────► unavailable before write
  A (same ID) ──► valid ───────────► ready ─────────────────► A saved
```

One **request** is one call, including a rejection or a probe. One
**completion** is a distinct valid ID saved on the task list. The service
recovery time is an input. The first save and the time all tasks are saved
come from the run. A dash means the event was never observed by the deadline.
A saved task gives no evidence that someone packed the boxes.

- **One attempt** passes every temporary rejection to the operator.
- **Immediate** tries on every available tick, starting at zero. One second
  is the clock resolution. There is no added delay.
- **Retry budget** gives each order one initial call and two retries. Waiting
  one second and then two seconds produces attempts at 0, 1 and 3.
- **Circuit breaker** shares a pause across this queue. Two consecutive
  temporary failures open the breaker, which stops calls for three seconds.
  One waiting order then tests the service. This is a half-open probe.
  Failure starts another pause. Success closes the breaker and lets the
  remaining orders through in the same tick. D never trips the breaker.

<details>
<summary>Compare your prediction with the observed runs</summary>

For the five-second outage and eight-second deadline, the local run produced
these results.

| Policy | Calls | First save | All saved | Pending at deadline |
|---|---:|---:|---:|---|
| One attempt | 4 | — | — | A, B, C |
| Immediate | 19 | 5 s | 5 s | None |
| Retry budget | 10 | — | — | A, B, C |
| Circuit breaker | 7 | 6 s | 6 s | None |

Count the breaker's seven calls by hand. At zero, D fails validation and A
and B get temporary rejections. C waits. At three, A probes too early. At
six, A succeeds and B and C follow. That gives 3 + 1 + 3 calls. Waiting
saves twelve calls relative to immediate retries and adds one second.

For the rush order, immediate retries and the budget each save all three
tasks at second one in seven calls. The breaker makes three calls and
misses the deadline before its first probe. For a nine-second outage,
none of the policies save a task by second eight. Hand A, B and C to the
service operator. D always goes to the order owner for correction.

</details>

## Decision record · Protect the shared packing service

**Proposed for the simulated queue.** The service operator owns the pause
and the list of pending IDs. The order owner corrects invalid input. For
the default targets choose the shared breaker. The one-attempt option has
the lowest traffic and leaves three cases for manual recovery. The budget
expires before recovery. Immediate retries save the work but exceed the
traffic target. A shorter deadline can favour a bounded retry instead.

Accept this policy for the exercise if the saved IDs are exactly A, B and C
by second eight, the trace contains at most ten calls, and D stops after
one rejection. Reopen the decision if calls take longer, another client
also retries, a queue cannot preserve pending work or the service starts
returning uncertain results. The simulation has one worker, no jitter, no
queue restart and no load feedback. Its timing values need separate tests
before use with a real service.

## Teach it back

An AI agent calls a tool to book a pickup. The tool times out. Can you use
the same retry schedule? Give the operator a two-sentence answer with a
check and a stopping condition.

<details>
<summary>One defensible answer</summary>

Look up the pickup by its stable ID because the tool may have saved it
before its reply was lost. If the receiver cannot report the outcome or
guarantee a safe repeat, stop automatic retries and give the case to the
operator for reconciliation.

Try the [lost reply lab](../order-confirmation/README.md) and the
[duplicate receiver rule](../../patterns/idempotent-consumer.md). In an
agent trace, two tool calls alone cannot tell you how many bookings exist.
The [observability lab](../ai-observability/README.md) explains which
metadata is available locally.

</details>

For a guided review, ask [$retry-review](../../skills/retry-review/SKILL.md)
to test your stop rule against a different deadline. The [blind retry
guide](../../anti-patterns/blind-retry.md) links to the original pattern
guidance. The timings and thresholds here are synthetic teaching choices.
