import { BlobStore } from "../store";

export class LoggingStore implements BlobStore {
  constructor(private readonly inner: BlobStore) {}
  async get(key: string) { return this.inner.get(key); }
  async put(key: string, data: Uint8Array) { console.log("put", key, data.length); return this.inner.put(key, data); }
  async delete(key: string) { return this.inner.delete(key); }
  async list(prefix: string) { return this.inner.list(prefix); }
  async close() { return this.inner.close(); }
}
