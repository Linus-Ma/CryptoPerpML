[CryptoPerpML](../README.md) / [Documentation](../README.md#documentation) / Deployment and recovery

# What survives a worker failure?

The private CTA deployment runs a virtual venue account and a local comparison on a Linux VPS. Four forward studies run on their own schedules and keep separate checkpoints. None of these processes depends on an interactive desktop session.

## Two short load tests

Both tests exercised CPU inference with generated inputs. Host samples covered 11.22 seconds in test A and 10.23 seconds in test B. The process group's peak memory was 1.355 and 1.147 GiB respectively. Public sampling and backup activity overlapped the second run. Host counters cannot attribute every byte to a particular worker.

[![VPS processor, memory, disk and network measurements](../figures/10-cloud.svg)](../figures/10-cloud.svg)

## Where a process boundary helped

In an early run, a wallet check interrupted a shared routing loop. The primary book stopped processing further requests and the local comparison also lost its turn. Reconciliation eventually agreed with every recorded fill. It could not reconstruct the work the loop had skipped.

I split execution by book. Each worker owns its journal, lock and decision clock. The primary handles virtual venue messages. The shadow has no credentials and matches locally. The system still has shared resource constraints, including host memory and a request budget. Splitting processes does not protect against losing the entire host.

| Observation | Operational response |
| --- | --- |
| Acknowledgement missing | Query the original identifier before taking further action |
| Fill and balance arrive out of order | Hold new exposure while the account evidence converges |
| Target never routed within its window | Preserve the omission in coverage reporting |
| A signed account check fails | Keep the local comparison independent of the account connection |
| A study misses its schedule | Investigate its own checkpoint and writer before resumption |

In a controlled replay, the local comparison progressed during an interruption to private account access. In the virtual venue study, incomplete execution remained visible after the books reconciled. The replay demonstrates isolation under a specific fault. It cannot establish uninterrupted execution at the venue.

## Probe coverage and controlled failures

[![Public endpoint latency, request weight, five-minute coverage and recovery drill results](../figures/11-monitoring.svg)](../figures/11-monitoring.svg)

The missing five-minute slot falls inside a host interruption. Each attempted check succeeded. Calling that 100% service availability would erase the interruption. In the separate reconnect drill, the worker recovered the single missing closed bar by its original time key. The [engineering aggregates](../evidence/engineering.json) retain relative timing and exclude network identities.

## Backup evidence

The private system uses scheduled off-host backups with encryption. Four scheduled backups were restored to a separate location and checked against recorded history. Restoring a copy does not make it the active writer. A takeover has to preserve single ownership.

The [offline journal](../perplab/journal.py) illustrates a smaller recovery problem.

1. A single SQLite writer starts an immediate transaction. Each event has a unique identity and a canonical JSON payload. A repeated identity with different content fails.
2. A SHA-256 link binds the sequence, identity, payload and previous digest. A reader checks the sequence and links, then rebuilds the accounts from the beginning.
3. The example uses the SQLite backup API to copy the database while the original connection is open. It reopens the copy read-only, checks the expected head and compares all recovered balances.
4. Temporary files expire when the run ends. The command retains no credentials, snapshots or logs.

A hash chain can detect accidental edits. Someone able to replace an entire history can also recompute its digests. Detecting that replacement requires a trusted head held separately. The demo retains its expected head in memory for the restore check. It provides no external attestation or remote backup.

## Offline Linux service example

[perplab-replay.service](../deploy/perplab-replay.service) shows how to run the same command once under systemd. It expects a readable copy at `/opt/perplab` and a virtual environment there. The service uses a temporary identity, private temporary files, network isolation and a read-only project directory. It contains no timer, restart loop or account access.

The service is a template for the local demonstration. The normal verification path is `python -m perplab` followed by `python -m unittest discover -s tests -v`. The private service definitions, infrastructure locations and operational state are excluded.

---

[Cloud infrastructure](../README.md#cloud-infrastructure) · [Next · Figure methods](figures.md)
