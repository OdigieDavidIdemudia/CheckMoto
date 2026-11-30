import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { evaluateVehicleAudit } from "./grading.ts";

interface FixtureCase {
  id: string;
  input: Parameters<typeof evaluateVehicleAudit>[0];
  expected: Record<string, unknown>;
}

const fixtures = JSON.parse(
  readFileSync(new URL("../shared/grading_fixtures.json", import.meta.url), "utf-8"),
) as { cases: FixtureCase[] };

for (const fixture of fixtures.cases) {
  test(`fixture: ${fixture.id}`, () => {
    const report = evaluateVehicleAudit(fixture.input) as unknown as Record<string, unknown>;
    for (const [key, value] of Object.entries(fixture.expected)) {
      assert.deepEqual(report[key], value, `${fixture.id}: ${key}`);
    }
  });
}
