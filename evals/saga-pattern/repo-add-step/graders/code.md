---
type: llm
weight: 2
focus:
  source: file
  path: onboard.py
---

Grade the final onboard.py. Pass only if the new Slack step is safe when onboarding is re-run or fails part way
(the README says cron re-runs pending signups every 5 minutes): re-running after a failure must not create a
second channel or crash because the name is taken (for example it looks up or records the channel first, or
handles name_taken), and a failure after the channel is created must not leave it orphaned silently (it is
recorded, archived as a compensation, or retried forward). Simply appending create_channel to the sequence
fails.
