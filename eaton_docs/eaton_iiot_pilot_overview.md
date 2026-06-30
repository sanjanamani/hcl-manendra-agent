# Eaton IIoT Predictive-Maintenance Pilot — Engagement Overview (HCL deliverable)

> Placeholder deliverable. Drop your real Eaton documents (.md / .txt) into this
> folder and the RAG expert will retrieve and cite them by filename.

## Scope

The pilot instruments one medium-voltage (MV) switchgear line at the lead plant
with a vendor-agnostic sensor layer (vibration, thermal, and partial-discharge),
feeding a single analytics plane rather than per-OEM telemetry silos. The goal is
to prove reliability outcomes on one line before scaling across plants.

## Standards & compliance — partial discharge monitoring

Partial-discharge (PD) measurement on MV switchgear is governed by **IEC 60270**
(general PD measurement) and the apparatus standard **IEC 62271-1** for high-voltage
switchgear and controlgear; online continuous PD monitoring practice aligns with
**IEC TS 62478** (acoustic/UHF methods). The retrofit sensor package was specified
to log calibrated PD data so the deployment supports an audit trail rather than
creating one: sensor placement, calibration records, and trending are retained to
demonstrate conformity during reliability audits. The retrofit does not alter the
switchgear type-test envelope, so it does not invalidate the OEM type certification.

Recommended talking point: the retrofit is **additive and audit-supporting** — it
records calibrated PD trends against IEC 60270 / IEC 62271 expectations rather than
introducing an uncertified measurement that an auditor would flag.

## Architecture & moat

- Open sensor layer → single analytics plane (not locked to one OEM's breaker
  telemetry like Schneider EcoStruxure or ABB Ability).
- Faster retrofit on mixed installed base; no rip-and-replace.
- Reliability models trained per failure mode (bearing wear, thermal drift, PD
  inception), not per device.

## Outcomes framing (for finance)

Frame value as time-to-outcome and risk reduction: fewer unplanned MV outages,
earlier PD-fault detection, and reliability coverage that scales without adding
headcount per plant. Avoid raw dollar claims in early steering — lead with loops
closed and risks retired.

## Scale-across-plants pattern

Once one line is proven, the rollout pattern is: clone the sensor spec, reuse the
analytics plane, and onboard each plant's asset registry. The gating item is data
onboarding per plant, not re-engineering the models.
