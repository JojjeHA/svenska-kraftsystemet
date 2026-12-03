# Nuclear dashboard – measured Swedish reactor generation

Optional frosted-blue Home Assistant `custom:button-card` for actual output from six reactors (Forsmark 1–3, Ringhals 3–4, Oskarshamn 3), reported installed capacity, outage information and original Nord Pool UMM links.

## Installation

Requires Svenska kraftsystemet **v0.1.16 or later** and [`custom:button-card`](https://github.com/custom-cards/button-card). Open a Home Assistant **Manual card** and paste the canonical, complete YAML from [nuclear-dashboard.yaml](nuclear-dashboard.yaml). Entity IDs may differ after older upgrades.

**The YAML is deliberately maintained in one place.** Previous copies embedded here have been removed to prevent older code from disagreeing with the actual dashboard file.

## Readings and interactions

Vattenfall and OKG report reactor measured generation in MW independently every five minutes. The card preserves real measured **0 MW**, but displays `—` when a measurement is missing or stale. Totals need complete reactor readings. Installed reactor reference capacities and UMM outage disclosures are not measured power output.

Individual reactor production MW, production percentages/bars, installed capacity MW and driftstatus all open the appropriate sensor's **More info** dialog with history and attributes; Nord Pool source links open separately. An outage capacity figure is displayed only when a qualifying outage is reported.

These are published, potentially delayed readings and must not be used for critical operational decisions. See [reactor generation](reactor-generation.md), [nuclear UMM](nuclear.md) and [limitations](data-and-limitations.md).
