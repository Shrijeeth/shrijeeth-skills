---
name: saga-pattern-compensations-for-steps
tags: [saga-pattern]
max_turns: 6
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

Our checkout calls these services in this order. Please write the compensating action for each step so a
failure anywhere rolls things back.

1. Payments: capture the full amount on the customer's card.
2. Inventory: reserve the items.
3. Loyalty: deduct the points the customer chose to redeem.
4. Shipping: book a courier pickup.
5. Email: send the order confirmation.
