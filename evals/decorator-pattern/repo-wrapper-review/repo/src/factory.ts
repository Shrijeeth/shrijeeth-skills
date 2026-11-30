import { S3Store } from "./s3-store";
import { LoggingStore } from "./wrappers/logging-store";
import { MetricsStore } from "./wrappers/metrics-store";
import { PrefixStore } from "./wrappers/prefix-store";
import { EncryptingStore } from "./wrappers/crypto/encrypting-store";

export function tenantStore(s3: any, tenant: string, key: Uint8Array) {
  return new MetricsStore(new LoggingStore(new EncryptingStore(new PrefixStore(new S3Store(s3, "blobs"), tenant + "/"), key)));
}
