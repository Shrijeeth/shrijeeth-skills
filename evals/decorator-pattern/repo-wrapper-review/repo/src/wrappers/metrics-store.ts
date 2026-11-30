import { BlobStore } from "../store";
import { metrics } from "../metrics";

export class MetricsStore implements BlobStore {
  constructor(private readonly inner: BlobStore) {}
  async get(key: string) { const t = Date.now(); try { return await this.inner.get(key); } finally { metrics.timing("get", Date.now() - t); } }
  async put(key: string, data: Uint8Array) { return this.inner.put(key, data); }
  async delete(key: string) { return this.inner.delete(key); }
  async list(prefix: string) { return this.inner.list(prefix); }
  async close() { return this.inner.close(); }
}
