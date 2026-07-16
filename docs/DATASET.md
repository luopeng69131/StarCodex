# StarNet Dataset Protocol

## Source

StarCodex uses the public measurement release from
[ConnectedSystemsLab/StarNet](https://github.com/ConnectedSystemsLab/StarNet).
The upstream repository provides the measurement archives and collection details.

## Inputs

Place the official regional ZIP archives in one directory. The processor finds
each `network_measurements.log` member and, when available, the corresponding
`sat_measurements.log` member.

## Segment Construction

For each measurement run, the processor:

1. reads the first and last valid network timestamps;
2. computes the number of complete fixed-duration intervals;
3. maps throughput and latency sample sequences proportionally to those intervals;
4. retains an interval when it meets both sample-count requirements; and
5. reports throughput, latency, source-run, region, and run-level handover summaries.

The default settings are:

| Setting | Value |
| --- | ---: |
| Segment duration | 600 s |
| Minimum throughput samples | 300 |
| Minimum latency samples | 300 |

The ZIP members are scanned as streams. The implementation uses two passes over
each network log to reproduce duration-based sample mapping without retaining a
complete multi-gigabyte log in memory.

## Outputs

`valid_segments.csv` contains one record per valid segment with throughput,
latency, region, source-run, and handover summary fields. `processing_audit.json`
records source archives, regional counts, runs seen, candidate windows, and
rejected windows.

With the three official archives used in the paper, the default protocol yields
5,814 valid 10-minute segments: 4,421 US, 1,150 OSN, and 243 VIC segments. Counts
may change if the upstream release changes.

## Command

```bash
starcodex prepare-starnet \
  --data-root /path/to/starnet-archives \
  --output outputs/starnet
```
