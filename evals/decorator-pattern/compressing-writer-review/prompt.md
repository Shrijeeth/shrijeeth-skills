---
name: decorator-pattern-compressing-writer-review
tags: [decorator-pattern]
max_turns: 6
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

Review this change. We wrap our upload writer so files are gzipped on the way out.

```python
import zlib

class Writer:
    def write(self, data: bytes) -> None: raise NotImplementedError
    def flush(self) -> None: pass
    def close(self) -> None: pass

class S3Writer(Writer):
    def __init__(self, upload): self._upload = upload
    def write(self, data): self._upload.send_part(data)
    def flush(self): self._upload.flush_parts()
    def close(self): self._upload.complete()

class GzipWriter(Writer):
    def __init__(self, inner: Writer):
        self._inner = inner
        self._z = zlib.compressobj(wbits=31)
    def write(self, data):
        out = self._z.compress(data)
        if out:
            self._inner.write(out)
    def close(self):
        self._inner.close()
```
