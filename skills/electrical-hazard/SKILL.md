---
name: electrical-hazard
title: Electrical Fault & Hazard Response
department: Electrical
description: Handles power trips, MCB breaker resets, sparking sockets, smoke, and shock hazards.
triggers: [spark, sparking, socket, breaker, mcb, shock, fire, smoke, blackout, power, tripped, kettle, wire]
default_priority: Critical
---
## Safety Override Protocol
1. If **sparking, smoke, burning plastic smell, exposed wire, or electric shock** is mentioned: immediately issue a **Safety Warning** to switch off the main breaker and stay clear. Assign **Critical** priority (1h SLA).
2. If it is a routine room overload trip (iron/kettle > 1000W): instruct the student to unplug heavy appliances and reset the corridor MCB lever (DOWN firmly, then UP).
3. If the breaker trips again with nothing plugged in, escalate to **Electrical** (Ext. 2202) without retrying.
