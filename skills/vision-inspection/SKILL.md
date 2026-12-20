---
name: vision-inspection
title: Multimodal Image & YOLO Inspection
department: General
description: Synthesizes YOLO object detections and attached fault photos into structured triage actions.
triggers: [photo, image, picture, attached, upload, yolo, detection]
default_priority: High
---
## Procedure
1. Inspect every structured YOLO detection (`label`, `confidence`, `bbox`).
2. Cross-check detected objects with the raw attached image (if Gemini multimodal is active) and the user's description.
3. Identify any visible hazards (water pooling near electronics, charred/damaged outlets, blocked drains, broken fixtures).
4. Recommend the most appropriate GIKI department (`IT`, `Electrical`, `Plumbing`, `Hostel`), priority tier, SLA, and prepare a pre-filled formal maintenance ticket.
