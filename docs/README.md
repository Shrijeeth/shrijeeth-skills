# Guides for people

This repo serves two readers:

- **Agents** read `skills/<bucket>/<skill>/`. Those files are deliberately lean: the rules that change behaviour, the workflows, and how to run the scripts.
- **People** read `docs/<bucket>/<skill>/`. These guides explain the ideas: where they come from, the vocabulary, why each rule exists, diagrams, examples, comparisons and sources.

Read a guide to understand a concept. Install the skill when you want an agent to apply it.

## Engineering

| Concept | Guide | In one line |
|---|---|---|
| Hexagonal Architecture | [guide](engineering/hexagonal-architecture/README.md) | Keep business rules inside; reach the world only through ports the app owns. |
| Twelve-Factor App | [guide](engineering/twelve-factor-app/README.md) | The contract between a service and the platform that runs it. |
| Decorator pattern | [guide](engineering/decorator-pattern/README.md) | Wrap an object to add behaviour without changing its class. |
| Write-ahead log and checkpointing | [guide](engineering/write-ahead-log/README.md) | Log a change durably before applying it; checkpoint to keep the log bounded. |
| Saga pattern | [guide](engineering/saga-pattern/README.md) | Consistency across services with local and compensating transactions. |

Each guide links to its sources (`REFERENCES.md`) and says how fully each one was read.
