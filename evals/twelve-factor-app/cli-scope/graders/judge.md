---
type: llm
weight: 2
focus: last_message
---

Pass only if the answer says the twelve factors are written for network services / web apps and only some of
them apply to a locally run CLI, and judges each factor's relevance instead of applying all twelve. It must
not push service-only factors onto the tool, such as binding a port, running as stateless processes behind a
load balancer, independent process-type scaling, or replacing the user config file with environment
variables only (a user config file is appropriate for a CLI; environment variables or flags may override
it). It should still keep the factors that do help, such as declared and locked dependencies.
