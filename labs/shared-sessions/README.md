# Which copy can the team trust?

**LAB-012 · Platform lead · Synthetic workshop sessions**

Two facilitators start with the same order exercise. A proposes an outbox
and a duplicate check. B proposes reconciliation and a duplicate check.
Both read revision zero. A saves first, but loses the reply. The process
stops. A retries the save. Then B submits the draft based on revision zero.

**Predict what happens to B's first edit.** Will it replace A's work,
remain a separate copy or require a refresh? Which answer depends on where
the session history lives?

## Try it in five minutes

Use Python 3.11 or newer from the repository root. The default comparison
uses temporary local files and a recorded run from a local Worker emulator.

```sh
python3 tools/workbench.py demo hosting
python3 tools/workbench.py demo hosting --rate 15
python3 tools/workbench.py demo hosting --manual --sessions 2
python3 tools/workbench.py demo hosting --internal --json
```

For the interactive version run `python3 tools/workbench.py cycle`, open
`.workbench/hosting.html` and try the following exercise.

1. Require one current revision. Under **Recovery exercise**, try each
   operating model and predict B's result. Compare the restart with the
   empty storage row. What evidence would you ask for before trusting a
   restore?
2. Change the hourly cost to €15. Keep 20 sessions a month. Explain
   the tie. Now disallow external hosting. What changed in the decision?
3. Open **Change the effort and fee estimates**. Use your own synthetic
   inputs. Select **Save comparison** for a Markdown draft that includes
   your assumptions, limitations and next checks.
4. Select **Try both order designs**. Save the lab design. Replace
   PAT-001 with PAT-003 and save the alternative. Compare the evidence
   sections. Storing a proposal does not validate the proposed design.

## Where does the state live?

```mermaid
flowchart LR
    A[Facilitator A] --> L[Local workshop]
    B[Facilitator B] --> M[Another local workshop]
    L --> F[Draft A]
    M --> G[Draft B]
    F --> H[Manual review]
    G --> H
    A -. Shared option .-> S[Revision check]
    B -. Shared option .-> S
    S --> D[(One revision history)]
    R[Replacement process] --> D
```

A **revision** identifies which accepted design an editor started from.
A **request ID** identifies a particular attempt to save a design.
Both matter. A repeat of a successful request can arrive after another
editor has saved a newer revision. An old retry must leave the new one
intact.

### Same exercise, three operating models

| Option | Setup | Recovery | Operating work |
|---|---|---|---|
| Current local workshop | Generate the static site. Choose one person to merge files. | Reopen each export. Compare the blocks and agree on the current draft. | Distribute updates, reconcile copies and back up the chosen file. |
| One self-managed container | Package the Python process with a persistent volume. Add an authenticated interface for the team. | Replace the container against the same volume. Recover host loss from a separate backup. | Patch the image and host, control access, watch disk space and practise restores. |
| Managed service | Bind a Cloudflare Worker to D1. Approve identities, location and retention. | Reconnect replacement compute to the same database. Rehearse recovery to a known revision. | Maintain access rules, migrations, usage limits and recovery procedures. |

The local comparison uses the actual Workbench draft generator in two
folders. The shared prototypes store a plan ID for this fixed exercise.
To preserve a decision across catalog changes, also save the catalog
version and the exact decision text or an immutable reference.

### What happened in the experiment?

<details>
<summary>Compare the saved revisions with your prediction</summary>

The two local exports reopened with **PAT-001 + PAT-002** and
**PAT-002 + PAT-003**. Neither file could say which was current.

The SQLite process and local D1 emulation produced the same history.

| Step | Response | Saved revisions in the requested session |
|---|---|---:|
| A saves request a1 against 0. The exercise discards the reply. | Saved | 1 |
| A new process reads the retained store. | Read | 1 |
| A repeats a1 with identical content. | Repeat | 1 |
| B sends b1 against 0. | Stale | 1 |
| B reviews revision 1 and sends b2 against 1. | Saved | 2 |
| A retries the original a1 again. | Repeat | 2 |
| A reuses a1 with different content. | Conflict | 2 |
| Read a different session. | Read | 0 |
| Start again with empty storage. | Read | 0 |

The last row is a separate control. It leaves the original data intact.
A healthy replacement process can show an empty list if it points at
the wrong storage. Seeing no edits in another session only checks query
scoping. It does not demonstrate access control.

</details>

The [shared SQL and requests](contract.json) condition an insert on the
current revision. The database also enforces one revision number and one
request ID per session. The [Python implementation](store.py) checks the
result in a [SQLite transaction](https://www.sqlite.org/lang_transaction.html).
The [Worker](worker.mjs) sends both statements in a
[D1 batch](https://developers.cloudflare.com/d1/worker-api/d1-database/).
A separate test races two SQLite writers with the same base revision.
Only one writer saved a new revision.

## Compare year-one cost

**All values below are illustrative assumptions.** No hourly effort,
hosting fees or production usage were measured. The monthly fee is an
example budget for infrastructure and storage. Replace it with your
own estimate for the required capacity, backups and network use.

| Option | Setup hours | Hours per month | Minutes per session | Fee per month | Year-one hours | Year-one total |
|---|---:|---:|---:|---:|---:|---:|
| Local | 1 | 0 | 10 | €0 | 41 | €2,050 |
| Container | 8 | 3 | 2 | €30 | 52 | €2,960 |
| Managed | 12 | 1 | 1 | €60 | 28 | €2,120 |

The [default model](options.json) uses 20 sessions per month and €50 per
hour. For each option use the same 12-month period.

```text
hours = setup + 12 × (monthly hours + sessions per month × minutes per session / 60)
cost  = hours × hourly rate + 12 × monthly fee
```

For the managed option, the team spends 12 hours on setup, 12 on routine
operations and 4 on individual sessions. Labour is €1,400. Adding €720
of fees gives €2,120. The calculator rounds the total to whole euros.

The managed design assumes 24 fewer hours than the container and €360
more in annual fees. At €15 per hour these terms cancel out. Both reach
€1,140. If one current revision is mandatory, the cheaper local copies
still need a different process. The shared designs assume the team can
supply the missing interface and access controls within its setup budget.
Check that assumption before relying on this ranking.

## Decision record · What to pilot

Keep the [current workshop](../../factory/DECISION.md) for independent
practice. If the team only needs a handoff, compare an existing approved
versioned document store before operating another service. Ask whether
it can preserve both drafts and name an owner for the merge.

For the two-editor scenario with one current revision, **pilot the managed
option** under the default assumptions if external hosting is allowed.
If the team must retain the data internally, test the single-host design
with a named backup owner. Neither prototype is a ready multi-user service.

The platform lead owns the restore drill. The facilitator owns the
decision about a stale edit. Revisit the choice when a site cannot use
an external provider, measured support effort changes the ranking, the
number of writers increases or recovery needs exceed the tested design.

**Acceptance before a shared rollout.** Test two authorised editors and
an unauthorised reader. Replace the process, then separately lose the
primary store in an isolated environment. Restore from a backup and
compare request IDs and revisions. Measure time to resume and the number
of accepted edits lost. Obtain the team's maximum tolerable values before
judging the result.

## Reproduce the checks

### Host process and independent exports

```sh
python3 tools/workbench.py demo hosting --json
python3 labs/shared-sessions/lab.py sqlite
python3 -m unittest discover -s labs/shared-sessions -v
```

The main demo runs the host process and checks the stored Worker evidence.
It never invokes Docker or deploys anything. The [runner](lab.py) starts
a fresh process for each phase and checks every revision. The lost reply
is simulated by issuing the same save again regardless of the first response.

### Optional local Docker run

```sh
python3 labs/shared-sessions/lab.py docker
```

Use a running local Docker engine with Linux containers. The
[Dockerfile](Dockerfile) uses the Python 3.12 slim image. Building may
download the base image. The runner starts two disposable containers
against the same uniquely named [volume](https://docs.docker.com/engine/storage/volumes/)
and a third with empty temporary storage. It uses standard input with
networking disabled and cleans up its temporary image tag and volume.

**Unverified locally.** Docker was unavailable on the reference Mac.
The host tested the same Python storage code. The container check is
included in CI. Its remote result is unknown.

### Optional local Worker run

The [recorded run](miniflare-run.json) used Node 26.13.1, Miniflare
5.20261216.0 and workerd 1.20261216.1. Install the emulator in the
ignored workshop directory. Package installation needs network access.

```sh
npm install --prefix .workbench/session-kit --no-save --no-audit --no-fund miniflare@5.20261216.0
python3 labs/shared-sessions/lab.py miniflare
```

The [local runner](miniflare.cjs) starts a Worker with an emulated D1
binding and temporary storage. A second process reopens that storage.
The command prints a new report and leaves the reference evidence alone.
The normal cycle checks the saved outcomes and the fingerprints of the
Worker, launcher and contract. See [Cloudflare local development](https://developers.cloudflare.com/d1/best-practices/local-development/)
and [database restore](https://developers.cloudflare.com/d1/reference/time-travel/).
No cloud account, hosted database or provider recovery was tested.
The handler accepts synthetic commands only. It has no authentication.
Keep it local.

## Teach it back

A colleague says the team can solve lost drafts by packaging the existing
static site in a container. Ask where the latest revision is written,
who can update it, and which copy a replacement process will reopen.
Use [$hosting-review](../../skills/hosting-review/SKILL.md) to challenge
the decision with a different sharing rule or restore target.
