# Earthquake test: rules fixed before seeing the data

Commit this file before downloading anything. Later changes must be listed at the bottom with a reason.

## Question
Do the detectors raise an alert after large earthquakes, without raising many others?

## Data
USGS catalogue, whole world, magnitude 4.5 and above, event type "earthquake", 2015-01-01 to 2024-12-31. Each earthquake is one event with value 1.

## Time scale
Earthquakes are far rarer than web requests, so time is compressed: one day of data is replayed as 60 seconds. No detector setting changes. In real time this means a 1 day window, a sample every 2 hours, 1 day of warm-up and a 10 day limit on a burst.

## Detectors
1. EWMA, `start_k` 2 (current default).
2. Scaled EWMA, `start_k` 3.
3. Simple comparison: alert when the last 24 hours hold at least twice the average daily count of the 30 days before them.

Known in advance: the default has a fixed minimum spread of 0.5 per second, which after compression is 30 earthquakes per day. It may miss a lot for that reason.

## What counts as a real burst
An earthquake of magnitude 7.0 or more, less than 70 km deep. Several within 24 hours count as one.

This is a stand-in, not ground truth: swarms and smaller main shocks can cause real bursts that will be scored as false alarms.

## Scoring
- Found: an alert starts within 24 hours after the large earthquake.
- Recall: large earthquakes found, out of all.
- Precision: alerts that start within 24 hours after one, out of all alerts.
- Also report the median delay in hours and alerts per year.

## Promises
No tuning on this data. Report all three detectors, whatever the result.

## Changes after first commit
None.
