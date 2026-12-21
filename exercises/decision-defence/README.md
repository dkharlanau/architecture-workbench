# Can a learner defend an architecture decision?

**EX-001 · Proposed assessment · Owner role — Learning lead**

A learner can name an idempotent consumer. Can they still protect a return
when another system cannot recognise a repeat? This exercise asks for a
decision, changes one assumption and checks whether the argument still holds.

## Run the session

Run `python3 tools/workbench.py cycle`. Choose one file for the audience.

- **For a first attempt**, open `.workbench/defence.html` in a fresh session.
  Give the learner the returns case without the examples, guide or outside
  help. Let them explain their own answer in writing or record their exact
  words. Ask for a prediction, a design, a failure test and a reason to change.
- **For a demonstration**, open `.workbench/examples.html`. This uses a
  separate lamp return. Both answers and scores are illustrative. Showing
  them first gives a learner practice with the method.
- **For a paper review**, copy the [scorecard](scorecard.md). Use the same
  criteria on both attempts.

After the decision is locked, reveal the new constraint. Ask the learner
to defend the original design or explain the change. Do not offer a hint yet.
A reviewer records a reason for each score. Select the observed option only
if the reviewer saw a first attempt without help. Otherwise use practice.

Now reveal the guide. Let the learner revise the answer and score the revision
separately. Download the scorecard before closing the tab. It includes both
answers and review notes. Use synthetic information only. Keep any voluntary
learner observations anonymous and separate from scripted or agent examples.

The exercise runs locally. The interface hides later prompts until the right
step. It cannot verify who wrote an answer, prevent outside help or secure
a formal exam. Reloading clears the form.

## A three-minute demonstration

1. **Predict.** A lamp enters stock, but the warehouse reply is lost. Read
   the first sample answer. Ask which record the clerk can actually see.
2. **Challenge.** Open **Boundary**. The first answer protects one desk
   record and retries the warehouse write. A second lamp could still enter
   the count. The reviewer gives zero on this criterion.
3. **Defend.** Open **Evidence** and read the guided answer. The test
   starts at ten lamps and expects eleven after a lost reply and two retries.
   The new plan waits for the hourly report. Ask what happens if the
   warehouse cannot wait an hour.

The fallback scores are 1, 0, 1, 1 before the guide and 2, 2, 2, 2 after it.
The second answer shows what a fuller explanation looks like. It gives no
evidence that an individual can produce it alone. The example test is a
prediction. No warehouse service was run.

## Revised lesson · Follow the second write

The first sample failed at the boundary. Teach the learner to draw two lines
before choosing a technology.

```text
Returns desk       Save R-12 once ─────────── wait for reply ── unknown
Warehouse          Receive R-12 ── add lamp ── reply lost
```

Ask, “Which line did your test check?” A desk record cannot tell us the
stock count. Check the warehouse effect by return ID before repeating an
uncertain action. Two valid returns may share an order ID. Protecting the
whole order could block a valid second return.

Compare immediate retry with waiting for a complete report. A short delay
can be reasonable if the report is reliable. A missing or late report needs
an owner. If a supported service guarantees safe retries for the same return,
that changes the options. See [blind retry](../../anti-patterns/blind-retry.md)
and [the consumer pattern](../../patterns/idempotent-consumer.md).

**Follow-up.** Give the learner a fresh example in another domain without
help. Ask them to identify the second write and propose a measurable test.
A higher score after guidance can also reflect familiarity with the problem.
The scores do not establish that the guide caused improvement.
