import { BlobStore } from "./store";
export class S3Store implements BlobStore {
  constructor(private readonly s3: any, private readonly bucket: string) {}
  async get(key: string) { return this.s3.get(this.bucket, key); }
  async put(key: string, data: Uint8Array) { await this.s3.put(this.bucket, key, data); }
  async delete(key: string) { await this.s3.delete(this.bucket, key); }
  async list(prefix: string) { return this.s3.list(this.bucket, prefix); }
  async close() { await this.s3.destroy(); }
}
