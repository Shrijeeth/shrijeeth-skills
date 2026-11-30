import { BaseStore } from "../../base-store";
import { BlobStore } from "../../store";
import { seal, open } from "./aead";

export class EncryptingStore extends BaseStore {
  constructor(private readonly inner: BlobStore, private readonly key: Uint8Array) { super(); }
  async get(k: string) { const c = await this.inner.get(k); return c && open(this.key, c); }
  async put(k: string, d: Uint8Array) { return this.inner.put(k, seal(this.key, d)); }
  async delete(k: string) { return this.inner.delete(k); }
}
