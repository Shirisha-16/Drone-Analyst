# Feature spec — Northline Drone Security Analyst

## Value to a property owner

A docked drone already flies the same yard every day. The owner does not need another video wall. They need a watcher that **remembers** what it saw, **interrupts** them only when a rule is broken, and **answers** “did that blue F150 come back?” without scrubbing hours of footage.

This agent is that watcher for a single fixed property.

## Key requirements

1. **Ingest telemetry and frames together.** Every observation is a waypoint plus a caption (stand-in for a camera/VLM frame) so “person at the gate” is always bound to time, GPS, altitude, and battery.
2. **Persistent object memory.** The same vehicle or person must keep an ID across the day so the system can say “entered twice,” not “saw a truck, later saw a truck.”
3. **Immediate, explainable alerts.** After-hours presence, gate loitering, unattended objects, and repeat vehicles fire as soon as the evidence exists, with a concrete recommendation — not a vague “anomaly detected.”

## Out of scope for this prototype

Live RTSP, trained detectors, multi-site fleets, and human review workflows. The seams for those are left in the architecture (perception module, SQLite index, rule engine).
