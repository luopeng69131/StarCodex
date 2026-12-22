# Data preparation

The upstream [StarNet project](https://github.com/ConnectedSystemsLab/StarNet#starnet-measurement-dataset)
provides the measurement archives and collection documentation. The original
[WetLinks](https://github.com/sys-uos/WetLinks) and
[Starlink road measurement](https://github.com/NUWiNS/LEONET26-A-Cross-US-View-of-Starlink-PoP-and-Satellite-Assignment-Strategy-to-Mobile-Users)
projects provide additional measurement sources. Use the upstream terms to
obtain and reuse their data.

## From StarNet log to simulator input

List the contents of a downloaded archive, pick one network measurement log,
and convert it:

~~~bash
python -m zipfile -l data/region.zip
starcodex convert-trace --archive data/region.zip \
  --member collection/run/network_measurements.log \
  --run-id example-run --segment-seconds 600 --output outputs/run.csv
~~~

`--member` uses the exact path printed by the ZIP listing. The converter reads
throughput observations from that member, averages valid readings within each
observed second, and assigns segment IDs by elapsed time. It writes the
simulator's four input columns and leaves unobserved seconds absent. Use the
generated CSV path in a [scenario](SIMULATOR.md); choose window durations and a
capacity cap that are appropriate for the traces.

## Inspect archive coverage

For archive-wide segment summaries:

~~~bash
starcodex prepare-starnet --data-root data --output outputs/starnet
~~~

This separate preprocessing utility streams regional ZIP members and exports
`valid_segments.csv` and `processing_audit.json`. By default it maps the
ordered throughput and latency samples proportionally into complete 600-second
intervals and retains intervals with at least 300 throughput and 300 latency
samples. Those summary rows describe archive coverage; use `convert-trace`
when the simulator needs original elapsed times and missing-second locations.

## Example inputs

[The walkthrough](../examples/simulator/) uses original synthetic traces. The
rows are small enough to inspect directly and contain deliberately placed drops
and storage boundaries. Replace them with your own processed measurements to
investigate a new scenario.
