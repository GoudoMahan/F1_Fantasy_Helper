import { vi } from "vitest";

import { constructors, drivers, seasonStatus } from "./fixtures";

export function mockFoundationApi(stale = false) {
  const source = { ...seasonStatus.source, isStale: stale };
  const responses: Record<string, unknown> = {
    "/api/meta/status?season=2026": { ...seasonStatus, source },
    "/api/assets?season=2026&kind=driver": { ...drivers, source },
    "/api/assets?season=2026&kind=constructor": { ...constructors, source },
  };
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL) => {
      const path = typeof input === "string" ? input : input.toString();
      const body = responses[path];
      if (body === undefined) return new Response("not found", { status: 404 });
      return Response.json(body);
    }),
  );
}
