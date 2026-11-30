import { BlobStore } from "../store";

export class ReadOnlyStore implements BlobStore {
  constructor(private readonly inner: BlobStore) {}
  async get(key: string) { return this.inner.get(key); }
  async put(_k: string, _d: Uint8Array): Promise<void> { throw new Error("read-only"); }
  async delete(_k: string): Promise<void> { throw new Error("read-only"); }
  async list(prefix: string) { return this.inner.list(prefix); }
  async close() { return this.inner.close(); }
}
