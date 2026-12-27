"""Run from the repository root with python3 tools/workbench.py --help."""
import argparse
import json
import sqlite3
import subprocess
import sys
import time

import observability
import obs_store

from workshop import (DEMOS, OUTPUT, ROOT, alert_runs, backlog, compose, contracts, decision, event_replay, hosting, library, order_access, ranked,
                      render, reservations, retry_lab, search, sensor_runs, vote, worker_race)


def check():
    for argv in (["tools/check_catalog.py"], ["tools/check_models.py"],
                 *[["-m", "unittest", "discover", "-s", folder, "-v"]
                   for folder in ("labs/order-confirmation", "labs/technology-api", "labs/pickup-recovery", "labs/worker-race",
                                  "labs/retry-policy", "labs/reservation-recovery", "labs/order-contracts",
                                  "labs/event-replay", "labs/order-access", "labs/shared-sessions",
                                  "labs/return-deadline", "labs/sensor-handoff", "tests")]):
        subprocess.run([sys.executable, "-B", *argv], cwd=ROOT, check=True)


def main():
    catalog, blocks, cases = library()
    parser = argparse.ArgumentParser(description="Learn, build and demonstrate a business decision.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("find", help="Search business symptoms").add_argument("query", nargs="+")
    commands.add_parser("blocks", help="List block contracts")
    for cmd, note in (("compose", "Write a draft decision to standard output"),
                      ("demo", "Run a synthetic case or replay recorded sensor tests")):
        sub = commands.add_parser(cmd, help=note)
        demos = [*cases, "race", "sensors", "retries", "reservations", "contracts", "replay", "access", "alerts", "hosting"]
        sub.add_argument("case", choices=demos if cmd == "demo" else cases)
        if cmd == "compose":
            sub.add_argument("blocks", nargs="*", help="Block IDs. Omit to use the reference design.")
            sub.add_argument("--due", type=int, help="Returns only, deadline in whole minutes after approval")
        else:
            sub.add_argument("--json", action="store_true", help="Show raw observations")
            sub.add_argument("--sessions", type=int, help="Hosting only, sessions per month (0–500)")
            sub.add_argument("--rate", type=int, help="Hosting only, euros per hour (0–300)")
            sub.add_argument("--manual", action="store_true", help="Hosting only, allow manual handoff")
            sub.add_argument("--internal", action="store_true", help="Hosting only, exclude external providers")
            for option in ("outage", "deadline"):
                sub.add_argument("--" + option, type=int, help="Retry lab only, in seconds (0–60)")
    obs = commands.add_parser("obs", help="Offline observability tools")
    obs.add_argument("action", choices=("doctor", "inspect", "capabilities", "maturity", "demo", "interruption-demo", "integration-trace-demo", "kpi-demo", "events", "export", "dashboard", "coverage", "timeline", "traces", "trace", "prune", "privacy-check", "hook-demo", "mcp-demo", "credit-demo", "trace-demo", "cost-demo", "cost", "usage-reconcile", "evaluate", "diagnosis-demo", "diagnosis-trace-demo", "otel-demo", "collector-demo", "collector-recovery", "collector-restart", "skill-demo", "skills", "jaeger-demo", "jaeger-restart", "jaeger-recovery", "verify-export"))
    obs.add_argument("trace_number", nargs="?", help="Trace token, synthetic JSON file, or Collector binary")
    obs.add_argument("--jaeger", help="Local Jaeger binary for backend experiments")
    obs.add_argument("--every-seconds", type=int, help="Repeat prune in the foreground every 1–86400 seconds")
    obs.add_argument("--format", dest="export_format", choices=('json', 'csv'), help="Local event export format")
    obs.add_argument("--human", action='store_true', help="Readable doctor report")
    obs.add_argument("--probe-versions", action='store_true', help="Run detected clients with --version in a temporary home")
    commands.add_parser("next", help="Show the ranked improvement queue")
    commands.add_parser("vote", help="Add one local vote for an open item").add_argument("id")
    commands.add_parser("cycle", help="Check the library and rebuild the offline workshop")
    args = parser.parse_args()
    if args.command == "demo":
        timing = {key: getattr(args, key) for key in ("outage", "deadline") if getattr(args, key) is not None}
        if timing and args.case != "retries":
            parser.error("--outage and --deadline apply only to demo retries")
        if args.case != "hosting" and (args.sessions is not None or args.rate is not None or args.manual or args.internal):
            parser.error("--sessions, --rate, --manual and --internal apply only to demo hosting")
        if args.case == "retries":
            lab = retry_lab()
            report = lab["simulate"](**timing)
            print(json.dumps(report, indent=2) if args.json else "\n".join(lab["summary"](report)))
            return 0
    if args.command == "obs":
        if (args.human or args.probe_versions) and args.action != 'doctor':
            parser.error('--human and --probe-versions apply only to obs doctor')
        if args.export_format and args.action != 'export':
            parser.error('--format applies only to obs export')
        if args.action == 'doctor':
            if args.trace_number is not None or args.every_seconds is not None or args.jaeger:
                parser.error('Use obs doctor with optional --human and --probe-versions')
            result = observability.doctor(probe_versions=args.probe_versions)
            if args.human:
                import obs_doctor
                print(obs_doctor.human(result))
            else:
                print(json.dumps(result, indent=2))
            return 0
        if args.action == 'capabilities':
            if args.trace_number is not None or args.every_seconds is not None or args.jaeger:
                parser.error('Use obs capabilities without extra arguments')
            import obs_capabilities
            print(json.dumps(obs_capabilities.report(), indent=2))
            return 0
        if args.action == 'inspect':
            if args.every_seconds is not None or args.jaeger:
                parser.error('Use obs inspect with an optional agent name')
            import obs_inspect
            try:
                result = obs_inspect.report(args.trace_number)
            except ValueError:
                parser.error('Unknown agent; use codex, claude, copilot, opencode, gemini or codemie')
            print(json.dumps(result, indent=2))
            return 0
        if args.action == 'integration-trace-demo':
            if args.trace_number is not None or args.every_seconds is not None or args.jaeger:
                parser.error('Use obs integration-trace-demo without extra arguments')
            import obs_integration_trace
            print(json.dumps(obs_integration_trace.run_demo(), indent=2))
            return 0
        if args.action == 'maturity':
            if not args.trace_number or args.every_seconds is not None or args.jaeger:
                parser.error('Supply a synthetic assessment JSON file')
            import obs_maturity
            try:
                result = obs_maturity.load(args.trace_number)
            except (ValueError, OSError, UnicodeError, RecursionError):
                print('Synthetic assessment unavailable: invalid input.', file=sys.stderr)
                return 1
            print(json.dumps(result, indent=2))
            return 0
        if args.action in {'jaeger-demo', 'jaeger-restart', 'jaeger-recovery', 'verify-export'}:
            if not args.trace_number or args.every_seconds is not None:
                parser.error('Supply a Collector binary and --jaeger JAEGER_BINARY')
            if not args.jaeger:
                parser.error('The local Jaeger binary is required')
            import obs_jaeger
            print(json.dumps(obs_jaeger.run_demo(args.trace_number, args.jaeger,
                                                restart=args.action == 'jaeger-restart',
                                                recovery=args.action == 'jaeger-recovery',
                                                verify=args.action == 'verify-export'), indent=2))
            return 0
        if args.jaeger:
            parser.error('--jaeger applies only to the local Jaeger experiments')
        if args.action == 'dashboard':
            if args.trace_number is not None or args.every_seconds is not None:
                parser.error('Use obs dashboard without extra arguments')
            import obs_dashboard
            from pathlib import Path
            from tempfile import TemporaryDirectory
            try:
                local = obs_dashboard.snapshot()
                with TemporaryDirectory() as folder:
                    render(blocks, cases, ranked(backlog()), Path(folder), local_observability=local)
                    destination = obs_dashboard.publish(Path(folder) / 'observability.html')
            except (ValueError, OSError) as error:
                print(str(error), file=sys.stderr)
                return 1
            print(json.dumps({'path': str(destination), 'events': local['events'],
                              'generated_at': local['generated_at']}))
            return 0
        if args.action == 'coverage':
            if args.trace_number is not None or args.every_seconds is not None:
                parser.error('Use obs coverage without extra arguments')
            import obs_coverage
            try:
                result = obs_coverage.report()
            except ValueError as error:
                print(str(error), file=sys.stderr)
                return 1
            print(json.dumps(result, indent=2))
            return 0
        if args.action == 'export':
            if args.trace_number is not None or args.every_seconds is not None:
                parser.error('Use obs export --format json or csv')
            import obs_export
            try:
                output = obs_export.render(args.export_format or 'json')
            except ValueError as error:
                print(str(error), file=sys.stderr)
                return 1
            sys.stdout.write(output)
            return 0
        if args.action in {'collector-demo', 'collector-recovery', 'collector-restart'}:
            if not args.trace_number or args.every_seconds is not None:
                parser.error('Supply a Collector binary')
            import obs_collector
            print(json.dumps(obs_collector.run_demo(args.trace_number, recovery=args.action == 'collector-recovery',
                                                  restart=args.action == 'collector-restart'), indent=2))
            return 0
        if args.action in {'cost', 'usage-reconcile', 'evaluate'}:
            if not args.trace_number:
                parser.error('Supply a synthetic JSON file')
            if args.every_seconds is not None:
                parser.error('--every-seconds requires prune')
            import obs_cost
            import obs_eval
            from pathlib import Path
            document = json.loads(Path(args.trace_number).read_text(encoding='utf-8'))
            report = (obs_cost.report(document) if args.action == 'cost' else
                      obs_cost.reconcile_usage(document) if args.action == 'usage-reconcile' else
                      obs_eval.evaluate(document))
            print(json.dumps(report, indent=2))
            return 0
        if args.action in {"traces", "trace"}:
            import obs_traces
            groups = obs_traces.groups(obs_store.list_events())
            if args.action == "traces" and args.trace_number is None:
                print(json.dumps(obs_traces.listing(groups), indent=2))
            elif args.action == "trace" and args.trace_number is not None:
                print(json.dumps(obs_traces.view(obs_traces.select(groups, args.trace_number)), indent=2))
            else:
                parser.error("Use obs traces or obs trace TOKEN from the listing")
            return 0
        if args.trace_number is not None:
            parser.error("Trace number applies only to obs trace")
        if args.every_seconds is not None:
            if args.action != "prune" or not 1 <= args.every_seconds <= 86400:
                parser.error("--every-seconds requires prune and an interval of 1–86400 seconds")
            try:
                while True:
                    print(json.dumps(obs_store.cleanup()), flush=True)
                    time.sleep(args.every_seconds)
            except (ValueError, OSError, sqlite3.Error):
                print('Retention unavailable; inspect the local store.', file=sys.stderr)
                return 1
            except KeyboardInterrupt:
                return 0
        if args.action == 'prune':
            try:
                print(json.dumps(obs_store.cleanup(), indent=2))
            except (ValueError, OSError, sqlite3.Error):
                print('Retention unavailable; inspect the local store.', file=sys.stderr)
                return 1
            return 0
        import obs_credit
        import obs_cost
        import obs_diagnosis
        import obs_otel
        import obs_skills
        import obs_demo
        import obs_interruption
        import obs_kpi
        import obs_diagnosis_trace
        actions = {"doctor": observability.doctor, "demo": observability.demo, "interruption-demo": obs_interruption.run_demo,
                   "kpi-demo": obs_kpi.demo,
                   "events": obs_store.list_events, "prune": obs_store.cleanup, "privacy-check": obs_store.privacy_check,
                   "timeline": lambda: obs_store.timeline(obs_store.list_events()),
                   "hook-demo": obs_demo.hook_demo, "mcp-demo": obs_demo.run_demo,
                   "credit-demo": obs_credit.run_demo,
                   "trace-demo": lambda: obs_credit.trace_lesson(obs_credit.run_demo()),
                   "cost-demo": obs_cost.demo, "diagnosis-demo": obs_diagnosis.demo,
                   "diagnosis-trace-demo": obs_diagnosis_trace.demo,
                   "otel-demo": obs_otel.run_demo, "skill-demo": obs_skills.run_demo,
                   "skills": lambda: obs_skills.summarize(obs_store.list_events())}
        result = actions[args.action]()
        print(json.dumps(result, indent=2))
        if args.action == 'privacy-check' and result['state'] in {'invalid', 'unavailable'}:
            return 1
    elif args.command == "find":
        import inventory
        query = " ".join(args.query)
        routes = inventory.match(inventory.cards(catalog, cases), query)
        if routes:
            print(inventory.describe(routes[0]))
            for item in routes[1:3]:
                print(f"  Related · {item['label']} · {item['kind']} · .workbench/index.html#{item['id']}")
        found = search(catalog, query)
        for row in found:
            print(f"{row['id']}  {row['business_symptom']}  [{row['maturity']}]  {row['path']}")
        if not found and not routes:
            print("No matching symptom. Try missing, duplicate, order or payment.")
    elif args.command == "blocks":
        for key, block in blocks.items():
            print(f"{key}  {block['name']}\n  {', '.join(block['needs'])} -> {', '.join(block['gives'])}")
    elif args.command == "compose":
        case = cases[args.case]
        if args.due is not None:
            if "clock" not in case or args.due < 0:
                parser.error("--due requires returns and a nonnegative minute")
            case = dict(case, clock=dict(case["clock"], due=args.due))
        selected = args.blocks or case["blocks"]
        print(decision(case, blocks, selected), end="")
        return int(bool(compose(case, blocks, selected)["gaps"]))
    elif args.command == "demo" and args.case == "hosting":
        inputs = {key: getattr(args, key) for key in ("sessions", "rate") if getattr(args, key) is not None}
        report = hosting(shared=not args.manual, external=not args.internal, **inputs)
        if args.json:
            print(json.dumps(report, indent=2))
            return 0
        print("LAB-012 · Local exports", report["local"])
        for key, label in [("sqlite", "Host SQLite"), ("miniflare", "Local D1 recording")]:
            rows = report[key]["rows"]
            print(f"{label} · recovered {len(rows[1]['history'])} · retry {rows[2]['result']} · "
                  f"old edit {rows[3]['result']} · after refresh {len(rows[4]['history'])} · "
                  f"empty storage {len(rows[-1]['history'])}")
        model = report["estimate"]
        print(f"Year one estimates · {model['sessions']} sessions/month · €{model['rate']}/hour")
        for key, row in model["totals"].items():
            print(f"{key:10} €{row['euros']:6} · {row['minutes']/60:.1f} hours · "
                  f"{'eligible' if row['eligible'] else 'excluded'}")
        print("Lowest eligible estimate · " + ", ".join(model["lowest_eligible"]))
        print("Illustrative fees and effort. The default run uses neither Docker nor a cloud account.")
    elif args.command == "demo" and args.case == "alerts":
        report = alert_runs()
        if args.json:
            print(json.dumps(report, indent=2))
            return 0
        print(f"LAB-001 · Alert opens at minute shown · Restart at {report['restart']} · "
              f"Threshold {report['threshold']} minutes")
        print("Run        First scan   Reply   Memory   Saved scan   Commit   Repeat changes")
        for name, scenario in report["scenarios"].items():
            runs = scenario["runs"]
            opened = [next((str(e["minute"]) for e in runs[k]["changes"] if e["state"] == "open"), "none")
                      for k in ("memory", "seen", "commit")]
            repeats = sum(len(run["repeat_changes"]) for run in runs.values())
            print(f"{name:10} {scenario['first_scan']:10} {scenario['recovery']:7} "
                  f"{opened[0]:>8} {opened[1]:>12} {opened[2]:>8} {repeats:16}")
        print("The order commits at 0. At 6 the receiver saves the confirmation but its reply is lost.")
        print("Each clock runs separately. Open alerts clear on the recorded reply. No page is sent.")
    elif args.command == "demo" and args.case == "access":
        report = order_access()
        if args.json:
            print(json.dumps(report, indent=2))
            return 0
        print("LAB-011 · Synthetic credentials · Fresh order per request")
        print("Caller                           R17 read    R17 release  R18 release  R19 release")
        results = {(row["case"], row["order"], row["action"]): row["decision"] for row in report["runs"]}
        for key, case in report["cases"].items():
            print(f"{case['label']:32} {results[key, 'R17', 'read']:11}",
                  " ".join(f"{results[key, order, 'release']:12}" for order in report["orders"]).rstrip())
        print("Allow means permitted. Other cells name the first failed check.")
        print(f"{len(results)} trials · {sum(row['writes'] for row in report['runs'])} release saved · "
              f"{report['repeat']['writes']} new writes on repeat. No warehouse contacted.")
    elif args.command == "demo" and args.case == "replay":
        report = event_replay()
        if args.json:
            print(json.dumps(report, indent=2))
            return 0
        print("LAB-010 · Synthetic pickup approvals · Closed batch", report["approved"])
        for name, feed in report["feeds"].items():
            print(f"\n{name.upper()} · through position {feed['through']} · delivered {feed['delivered']}")
            for step in ("old", "mixed", "restart"):
                row = feed[step]
                print(f"{step:8} saved {row['before']['saved']} · held {row['held']} · "
                      f"missing {row['missing']} · backfill {row['backfill']}")
        print("\nP2 comes from the closed list. Leave P4 for the next batch. No physical pickup ran.")
    elif args.command == "demo" and args.case == "contracts":
        report = contracts()
        if args.json:
            print(json.dumps(report, indent=2))
            return 0
        print("LAB-009 · Synthetic POST /orders · Fresh store per request")
        print("Client     Server     Status  Orders  Pending  Result")
        for client in report["requests"]:
            for name, server in report["servers"].items():
                row = server["results"][client]
                print(f"{client:10} {name:10} {row['status']:6} {row['orders']:7} {row['pending']:8}  {row['message']}")
        print("\nRetry O-17 across versions · Same store reopened each time")
        for row in report["replay"]:
            print(f"{row['server']:10} {row['status']}  {row['message']} · "
                  f"{row['orders']} order · {row['pending']} pending")
    elif args.command == "demo" and args.case == "reservations":
        report = reservations()
        if args.json:
            print(json.dumps(report, indent=2))
            return 0
        print("LAB-008 · Synthetic cancellation · R-17 · R-18 keeps one unit")
        for name, rows in report["runs"].items():
            print(f"\n{name.title():17} Action     Result                   Owed   Free   Owner")
            for row in rows:
                print(f"{row['actor']:17} {row['action']:10} {row['result']:22} "
                      f"€{row['outstanding_cents']/100:6.2f} {row['available']:5}   {row['owner'] or 'Closed'}")
            print(f"Saved releases {rows[-1]['releases']} · saved refunds {rows[-1]['refunds']}")
        print("\nBefore anyone intervenes")
        for name, row in report["before_intervention"].items():
            print(f"{name.title():8} {row['available']} free · €{row['outstanding_cents']/100:.2f} owed · {row['owner']}")
        print("Owed and free stock come from the ledgers. A lost reply leaves the case open.")
    elif args.command == "demo" and args.case == "sensors":
        reports = sensor_runs()
        if args.json:
            print(json.dumps({"source": "Recorded local runs", "ems": "Plan only", **reports}, indent=2))
            return 0
        print("LAB-004 · Recorded local runs · TIBCO EMS plan only")
        for name, report in reports.items():
            print(name, report.get("server", "HiveMQ → Kafka"))
            for case, row in report["cases"].items():
                steps = [f"{field} {' → '.join(row[field])}"
                         for field in ("received", "mqtt", "kafka") if field in row]
                saved = row["saved"] if "saved" in row else len(row["rows"])
                print(f"  {case:8} {' · '.join(steps)} · saved {saved}")
    elif args.command == "demo" and args.case == "race":
        report = worker_race()
        if args.json:
            print(json.dumps(report, indent=2))
            return 0
        print(f"LAB-003 · SQLite {report['sqlite']} · two connections · wait {report['wait_ms']} ms")
        for case in report["cases"].values():
            print(f"\nR-17 · A and B request {case['inputs']} units respectively")
            for strategy in ("plain", "unique", "guarded"):
                run = case[strategy]
                print(f"{strategy:8} A {run['results'][0]:10} B {run['results'][1]:10} "
                      f"tasks {len(run['saved'])} · quantities {run['saved']}")
        print(f"\nHeld lock · wait {report['probe_ms']} ms · {report['lock']}")
    elif args.command == "demo":
        case = cases[args.case]
        report = DEMOS[case["lab"]]()
        if args.json:
            print(json.dumps(report["raw"], indent=2))
            return 0
        print(case["title"], "·", case["lab"], "· Synthetic SQLite run")
        print(case["question"], "\n")
        for title, step in report["steps"]:
            print(f"{title} — {step}")
        print()
        for row in [report["columns"], *report["rows"]]:
            print("{:<27} {:>13} {:>14}".format(*row))
        if "release" in report["raw"]:
            print("\nP3 release history")
            for row in report["raw"]["release"]["steps"]:
                print("{action} — {result} · saved releases {count}".format(**row))
        print("\n" + case["lesson"] + "\n" + case["open"])
    elif args.command in {"vote", "next"}:
        tasks = backlog()
        if args.command == "vote":
            vote(args.id, tasks)
        for row in ranked(tasks):
            print("{priority}  {id}  {votes} vote(s)  {title}".format(**row))
    elif args.command == "cycle":
        check()
        tasks = ranked(backlog())
        render(blocks, cases, tasks)
        print(f"Open {OUTPUT / 'index.html'}")
        print(f"Next suggestion — {tasks[0]['id']} · {tasks[0]['title']}\n{OUTPUT / 'next.md'}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except subprocess.CalledProcessError as error:
        sys.exit(f"Checks failed. The previous workshop may be stale. Exit code {error.returncode}.")
    except (ValueError, OSError, KeyError) as error:
        sys.exit(f"Workbench error — {error}")
