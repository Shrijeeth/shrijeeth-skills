# References

## Primary sources

- Wikipedia, "Write-ahead logging". https://en.wikipedia.org/wiki/Write-ahead_logging
- Unmesh Joshi, _Patterns of Distributed Systems_ (Addison-Wesley, 2023), pattern summaries on martinfowler.com. Only the summaries were read; the full chapters are in the book.
  - Write-Ahead Log: https://martinfowler.com/articles/patterns-of-distributed-systems/write-ahead-log.html
  - Segmented Log: https://martinfowler.com/articles/patterns-of-distributed-systems/segmented-log.html
  - Low-Water Mark: https://martinfowler.com/articles/patterns-of-distributed-systems/low-watermark.html
- PostgreSQL documentation (current version):
  - Write-Ahead Logging: https://www.postgresql.org/docs/current/wal-intro.html
  - Reliability: https://www.postgresql.org/docs/current/wal-reliability.html
  - WAL Configuration (checkpoints): https://www.postgresql.org/docs/current/wal-configuration.html
  - Asynchronous Commit: https://www.postgresql.org/docs/current/wal-async-commit.html
  - Error Handling (`data_sync_retry`): https://www.postgresql.org/docs/current/runtime-config-error-handling.html
- SQLite, "Write-Ahead Logging". https://sqlite.org/wal.html
- C. Mohan, D. Haderle, B. Lindsay, H. Pirahesh, P. Schwarz, "ARIES: a transaction recovery method supporting fine-granularity locking and partial rollbacks using write-ahead logging", ACM TODS 17(1), 1992. https://dl.acm.org/doi/10.1145/128765.128770. Read here through Wikipedia's summary: https://en.wikipedia.org/wiki/Algorithms_for_Recovery_and_Isolation_Exploiting_Semantics

## Durability research and reports

- Jonathan Corbet, "PostgreSQL's fsync() surprise", LWN, 2018. https://lwn.net/Articles/752063/
- T. S. Pillai et al., "All File Systems Are Not Created Equal: On the Complexity of Crafting Crash-Consistent Applications", OSDI 2014. https://www.usenix.org/conference/osdi14/technical-sessions/presentation/pillai. Only the abstract was read; specifics in this skill come through Dan Luu's summary.
- Dan Luu, "Files are hard". https://danluu.com/file-consistency/

## Checkpointing

- Wikipedia, "Application checkpointing". https://en.wikipedia.org/wiki/Application_checkpointing
- Apache Flink, "Stateful Stream Processing". https://nightlies.apache.org/flink/flink-docs-stable/docs/concepts/stateful-stream-processing/. Read only as a summary; check the current docs before relying on details.

## Further reading

- Alex Petrov, _Database Internals_ (O'Reilly, 2019), cited by Wikipedia.
- Joseph M. Hellerstein, Michael Stonebraker, James Hamilton, "Architecture of a Database System" (2007), cited by Wikipedia.
