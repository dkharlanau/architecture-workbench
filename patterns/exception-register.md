# Exception register

**PAT-004 · Demonstrated in [LAB-002](../labs/pickup-recovery/README.md)**

Two systems agree on a pickup ID but disagree on the quantity. A silent
overwrite could send the wrong goods. Repeating the same request will not
decide which number is right.

Keep the original record. Store the key, both values and a responsible role
in a durable list. Use one open item for each dispute in a fixed batch.
The warehouse lead can then compare the evidence. For changing inputs, add
a version to the key and keep the history.

An existing case management tool may already support ownership, due dates and
closure. A local table is enough for the exercise. In a live process, decide
who blocks work, how long an item can wait and who checks that it was resolved.
A growing list without follow-up is another failure mode.

**Check.** Run [reconciliation](reconciliation.md) twice and reopen the
register. Expect one P3 exception with both quantities and one owner.
The release exercise then records the lead’s decision separately. The original
values stay available after restart. No physical dispatch takes place.
