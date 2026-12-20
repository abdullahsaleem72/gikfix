---
name: wifi-triage
title: Campus Wi-Fi & Eduroam Triage
department: IT
description: Diagnoses GIK-Student and Eduroam connectivity, captive portal, and lab network faults.
triggers: [wifi, wi-fi, eduroam, internet, network, portal, dns, slow, disconnect, router]
default_priority: Medium
---
## Procedure
1. Confirm network name (`GIK-Student` vs `eduroam`) and building/room.
2. Guide user to forget the network, verify `u<reg_no>@giki.edu.pk` credentials, and set Eduroam to `PEAP` / `MSCHAPv2`.
3. Suggest flushing DNS (`ipconfig /flushdns`) or opening `portal.giki.edu.pk`.
4. If multiple students in a lab/hall are offline or an access point LED is blinking red, escalate immediately to **IT** (High priority if academic lab).
