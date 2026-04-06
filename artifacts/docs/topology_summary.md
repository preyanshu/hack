# Target Topology Summary

## Overview

- Applications analyzed: 7
- Demanded producer-consumer flows: 4
- Target inter-QM channels: 2

## Complexity

- As-is composite score: 41.0
- Target composite score: 16.5
- Reduction: 24.5
- Security crossings reduced from 4 to 0
- Cycle edges in target: 0

## Interpretation

- The optimizer enforces exactly one queue manager per application.
- Producers write to remote queues on their assigned local queue manager.
- Consumers read from local queues hosted on their assigned queue manager.
- Sender/receiver channel pairs are synthesized only where inter-QM demand exists.
