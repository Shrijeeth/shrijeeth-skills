import { BlobStore } from "./store";

/** Convenience base: subclasses implement get/put/delete. */
export abstract class BaseStore implements BlobStore {
  abstract get(key: string): Promise<Uint8Array | undefined>;
  abstract put(key: string, data: Uint8Array): Promise<void>;
  abstract delete(key: string): Promise<void>;
  async list(_prefix: string): Promise<string[]> { return []; }
  async close(): Promise<void> {}
}
