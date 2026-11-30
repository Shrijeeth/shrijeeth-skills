import { BlobStore } from "../store";

export class PrefixStore implements BlobStore {
  constructor(private readonly inner: BlobStore, private readonly prefix: string) {}
  async get(key: string) { return this.inner.get(this.prefix + key); }
  async put(key: string, data: Uint8Array) { return this.inner.put(this.prefix + key, data); }
  async delete(key: string) { return this.inner.delete(this.prefix + key); }
  async list(prefix: string) { return (await this.inner.list(this.prefix + prefix)).map(k => k.slice(this.prefix.length)); }
  async close() { return this.inner.close(); }
}
