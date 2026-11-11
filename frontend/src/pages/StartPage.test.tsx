// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { StartPage } from "./StartPage";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function stubFetch(impl: () => Promise<Response>): void {
  vi.stubGlobal("fetch", vi.fn(impl));
}

async function expectUnreachable(): Promise<void> {
  render(<StartPage />);
  expect(await screen.findByText("Backend unreachable")).toBeTruthy();
  expect(screen.queryByText(/version/i)).toBeNull();
}

describe("health-check", () => {
  it("WHEN a user opens / and the request to /api/health fails with a network error THEN the page shows 'Backend unreachable' and no version", async () => {
    stubFetch(() => Promise.reject(new TypeError("Failed to fetch")));

    await expectUnreachable();
  });

  it("WHEN a user opens / and /api/health answers with status 500 THEN the page shows 'Backend unreachable' and no version", async () => {
    stubFetch(() =>
      Promise.resolve(
        new Response(JSON.stringify({ status: "ok", version: "0.1.0" }), {
          status: 500,
        }),
      ),
    );

    await expectUnreachable();
  });

  it.each([
    ["an HTML page", "<html><body>Bad gateway</body></html>"],
    ["a status that is not ok", '{"status": "down", "version": "0.1.0"}'],
    ["a version that is not a string", '{"status": "ok", "version": 1}'],
    ["a JSON value that is not an object", "null"],
  ])(
    "WHEN /api/health answers with status 200 but the body is not a health response (%s) THEN the page shows 'Backend unreachable' and no version",
    async (_name, body) => {
      stubFetch(() => Promise.resolve(new Response(body, { status: 200 })));

      await expectUnreachable();
    },
  );

  it("WHEN the start page has loaded and the request to /api/health has not answered yet THEN the page shows 'Checking backend…'", () => {
    stubFetch(() => new Promise<Response>(() => {}));

    render(<StartPage />);

    expect(screen.getByRole("heading", { name: "pi-gallery" })).toBeTruthy();
    expect(screen.getByText("Checking backend…")).toBeTruthy();
    expect(screen.queryByText("Backend unreachable")).toBeNull();
  });
});
