# Worked example: Cockburn's discount app

Cockburn's 2005 article grows a tiny app in stages: `discount(amount) = amount * rate(amount)`, where the rate comes from a database. Here it is in modern TypeScript, then the same core in Python.

- Driving port: `ForCalculatingDiscounts`, used by tests, an HTTP adapter, a CLI…
- Driven port: `ForGettingDiscountRates`, implemented by an in-memory double and Postgres. (Cockburn's original calls it `RateRepository`; either name fits the rules.)

## Folder layout

One common layout. Neither Cockburn's article nor the book prescribes folders; this is a convention. What the pattern requires is that `app/` imports nothing from `adapters/` or infrastructure packages.

```
src/
  app/                    # the hexagon
    ports.ts              # driving and driven ports (owned by the app)
    discounter.ts         # business rules
  adapters/
    driving/http.ts       # uses ForCalculatingDiscounts
    driven/postgres-rates.ts  # implements ForGettingDiscountRates
  main.ts                 # configurator
test/
  doubles/in-memory-rates.ts
  discounter.test.ts      # stage 1: acceptance at the driving port
  rates.contract.ts       # stage 3: same suite for every rates adapter
```

Check it with:

```bash
python3 <skill-dir>/scripts/check_hexagon.py --app src/app --adapters src/adapters --adapters src/main.ts --forbid express --forbid pg
```

## TypeScript

### Ports (inside the app)

```ts
// src/app/ports.ts
export interface ForCalculatingDiscounts {
  discount(amount: number): Promise<number>;
}

export interface ForGettingDiscountRates {
  /** Rate for this amount, or throws RatesUnavailable. */
  rateFor(amount: number): Promise<number>;
}

export class InvalidAmount extends Error {}
export class RatesUnavailable extends Error {}
```

The driven port is async because the production adapter does I/O. Its error is the app's own type, not a `pg` error.

### The app

```ts
// src/app/discounter.ts
import { InvalidAmount, type ForCalculatingDiscounts, type ForGettingDiscountRates } from "./ports";

export class Discounter implements ForCalculatingDiscounts {
  constructor(private readonly rates: ForGettingDiscountRates) {}

  async discount(amount: number): Promise<number> {
    if (amount < 0) throw new InvalidAmount("amount must not be negative");
    return amount * (await this.rates.rateFor(amount));
  }
}
```

Real code would use integer cents or a decimal type for money; plain numbers keep the example short.

### Test double (driven adapter for tests)

```ts
// test/doubles/in-memory-rates.ts
import type { ForGettingDiscountRates } from "../../src/app/ports";

export type RateBand = { minAmount: number; rate: number };

export class InMemoryRates implements ForGettingDiscountRates {
  constructor(private readonly bands: RateBand[]) {}

  async rateFor(amount: number): Promise<number> {
    const band = [...this.bands]
      .sort((a, b) => b.minAmount - a.minAmount)
      .find((b) => amount >= b.minAmount);
    return band?.rate ?? 0;
  }
}
```

### Stage 1: acceptance test at the driving port

```ts
// test/discounter.test.ts
import { test } from "node:test";
import assert from "node:assert/strict";
import { Discounter } from "../src/app/discounter";
import { InvalidAmount } from "../src/app/ports";
import { InMemoryRates } from "./doubles/in-memory-rates";

const app = new Discounter(new InMemoryRates([
  { minAmount: 0, rate: 0.01 },
  { minAmount: 100, rate: 0.05 },
]));

test("small amounts get the base rate", async () => {
  assert.equal(await app.discount(50), 0.5);
});

test("large amounts get the higher rate", async () => {
  assert.equal(await app.discount(200), 10);
});

test("negative amounts are rejected", async () => {
  await assert.rejects(app.discount(-1), InvalidAmount);
});
```

No database, no server. This is where most tests live.

### Real driven adapter

```ts
// src/adapters/driven/postgres-rates.ts
import type { Pool } from "pg";
import { RatesUnavailable, type ForGettingDiscountRates } from "../../app/ports";

export class PostgresRates implements ForGettingDiscountRates {
  constructor(private readonly pool: Pool) {}

  async rateFor(amount: number): Promise<number> {
    try {
      const { rows } = await this.pool.query<{ rate: string }>(
        "select rate from discount_rates where min_amount <= $1 order by min_amount desc limit 1",
        [amount],
      );
      return rows.length > 0 ? Number(rows[0].rate) : 0;
    } catch (cause) {
      throw new RatesUnavailable("could not read discount rates", { cause });
    }
  }
}
```

The SQL picks a band, which is the same lookup the in-memory double does. The business rule (`amount * rate`, no negatives) stays in the app.

### Stage 3: one contract, every adapter

```ts
// test/rates.contract.ts
import { test } from "node:test";
import assert from "node:assert/strict";
import type { ForGettingDiscountRates } from "../src/app/ports";
import type { RateBand } from "./doubles/in-memory-rates";

export function ratesContract(name: string, make: (bands: RateBand[]) => Promise<ForGettingDiscountRates>) {
  const bands = [{ minAmount: 0, rate: 0.01 }, { minAmount: 100, rate: 0.05 }];

  test(`${name}: picks the highest band at or below the amount`, async () => {
    const rates = await make(bands);
    assert.equal(await rates.rateFor(100), 0.05);
    assert.equal(await rates.rateFor(99), 0.01);
  });
}

// Run it against both:
//   ratesContract("in-memory", async (b) => new InMemoryRates(b));
//   ratesContract("postgres", async (b) => { await seedTestDb(pool, b); return new PostgresRates(pool); });
```

### Driving adapter

```ts
// src/adapters/driving/http.ts
import express from "express";
import { InvalidAmount, RatesUnavailable, type ForCalculatingDiscounts } from "../../app/ports";

export function httpAdapter(app: ForCalculatingDiscounts) {
  const server = express();
  server.get("/discount", async (req, res) => {
    const amount = Number(req.query.amount);
    if (!Number.isFinite(amount)) {
      res.status(400).json({ error: "amount must be a number" }); // trust-boundary check: translation
      return;
    }
    try {
      res.json({ discount: await app.discount(amount) });
    } catch (err) {
      if (err instanceof InvalidAmount) res.status(422).json({ error: err.message });
      else if (err instanceof RatesUnavailable) res.status(503).json({ error: "try again later" });
      else res.status(500).json({ error: "internal error" });
    }
  });
  return server;
}
```

It parses input, calls the port, and maps app errors to HTTP. Nothing else.

### Configurator

```ts
// src/main.ts
import { Pool } from "pg";
import { Discounter } from "./app/discounter";
import { PostgresRates } from "./adapters/driven/postgres-rates";
import { httpAdapter } from "./adapters/driving/http";

const rates = new PostgresRates(new Pool({ connectionString: process.env.DATABASE_URL }));
const app = new Discounter(rates);
httpAdapter(app).listen(Number(process.env.PORT ?? 3000));
```

The only file that knows both `PostgresRates` and `httpAdapter`. Swapping Postgres for a REST rates service changes one line here plus one new adapter.

## Python

The same core with `typing.Protocol` for ports and `Decimal` for money.

```python
# app/ports.py
from decimal import Decimal
from typing import Protocol


class InvalidAmount(Exception): ...
class RatesUnavailable(Exception): ...


class ForCalculatingDiscounts(Protocol):
    def discount(self, amount: Decimal) -> Decimal: ...


class ForGettingDiscountRates(Protocol):
    def rate_for(self, amount: Decimal) -> Decimal: ...
```

```python
# app/discounter.py
from decimal import Decimal

from app.ports import ForGettingDiscountRates, InvalidAmount


class Discounter:
    def __init__(self, rates: ForGettingDiscountRates) -> None:
        self._rates = rates

    def discount(self, amount: Decimal) -> Decimal:
        if amount < 0:
            raise InvalidAmount("amount must not be negative")
        return amount * self._rates.rate_for(amount)
```

```python
# tests/doubles.py
from decimal import Decimal


class InMemoryRates:
    def __init__(self, bands: list[tuple[Decimal, Decimal]]) -> None:
        self._bands = sorted(bands, reverse=True)  # (min_amount, rate), highest first

    def rate_for(self, amount: Decimal) -> Decimal:
        return next((rate for minimum, rate in self._bands if amount >= minimum), Decimal(0))
```

```python
# tests/test_discounter.py
from decimal import Decimal

import pytest

from app.discounter import Discounter
from app.ports import InvalidAmount
from tests.doubles import InMemoryRates

app = Discounter(InMemoryRates([(Decimal(0), Decimal("0.01")), (Decimal(100), Decimal("0.05"))]))


def test_large_amounts_get_the_higher_rate():
    assert app.discount(Decimal(200)) == Decimal("10.00")


def test_negative_amounts_are_rejected():
    with pytest.raises(InvalidAmount):
        app.discount(Decimal(-1))
```

```python
# main.py  (configurator)
import os

import psycopg

from adapters.driven.postgres_rates import PostgresRates
from adapters.driving.http import make_http_app
from app.discounter import Discounter

conn = psycopg.connect(os.environ["DATABASE_URL"])
http_app = make_http_app(Discounter(PostgresRates(conn)))
```

`Protocol` gives structural typing, so `InMemoryRates` and `PostgresRates` satisfy the port without inheriting from it, and the app never imports them.

## Other languages in one line each

- **Go:** ports are small interfaces declared in the app package, where they are consumed. Adapters live in their own packages. `main` wires them.
- **Java/Kotlin:** ports are interfaces in the app module. Adapters live in separate Gradle/Maven modules that depend on it, so the compiler enforces rule 1. Spring's `@Configuration` can be the configurator, but keep Spring annotations out of the app module.
- **C#:** ports in the app project, adapters in projects that reference it, wiring in `Program.cs`.
