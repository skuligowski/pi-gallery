// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { StartPage } from "./StartPage";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("health-check", () => {
  it.each([
    ["a network error", () => Promise.reject(new TypeError("Failed to fetch"))],
    [
      "status 500",
      () =>
        Promise.resolve(
          new Response(JSON.stringify({ status: "ok", version: "0.1.0" }), {
            status: 500,
          }),
        ),
    ],
  ])(
    "WHEN a user opens / and the request to /api/health fails with %s THEN the page shows 'Backend unreachable' and no version",
    async (_name, impl) => {
      vi.stubGlobal("fetch", vi.fn(impl));

      render(<StartPage />);

      expect(await screen.findByText("Backend unreachable")).toBeTruthy();
      expect(screen.queryByText(/version/i)).toBeNull();
    },
  );
});
