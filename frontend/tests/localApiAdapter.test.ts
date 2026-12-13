import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const TOKEN = "synthetic-local-pairing-token-with-more-than-32-chars";
const responseBody = {
  sessionId: "synthetic-session",
  originalText: "Synthetic document",
  pseudonymizedText: "Synthetic document",
  entities: [],
  mappingTable: {},
  downloadUrl: "/api/v1/download/synthetic-session",
};

const fetchMock = vi.fn<typeof fetch>();

async function loadAdapter() {
  vi.resetModules();
  vi.stubEnv("VITE_LOCAL_API_BASE_URL", "http://127.0.0.1:8000");
  return import("../src/services/localApiAdapter");
}

function input() {
  return {
    file: new File(["synthetic pdf bytes"], "synthetic.pdf", { type: "application/pdf" }),
    documentType: "cv" as const,
    language: "en" as const,
  };
}

beforeEach(() => {
  fetchMock.mockReset();
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

describe("Local AI pairing token transport", () => {
  it("sends a configured token only to the validated loopback anonymize endpoint", async () => {
    fetchMock.mockResolvedValue(Response.json(responseBody));
    const { localApiProcessor, setLocalApiPairingToken } = await loadAdapter();
    setLocalApiPairingToken(TOKEN);

    await localApiProcessor(input(), new AbortController().signal);

    expect(fetchMock).toHaveBeenCalledOnce();
    const [url, request] = fetchMock.mock.calls[0];
    expect(url).toBe("http://127.0.0.1:8000/api/v1/anonymize");
    expect(request?.headers).toEqual({ "X-TrustExtract-Local-Token": TOKEN });
    expect(String(url)).not.toContain(TOKEN);
  });

  it("does not send an absent token", async () => {
    fetchMock.mockResolvedValue(Response.json({ detail: "Pairing required." }, { status: 401 }));
    const { localApiProcessor, setLocalApiPairingToken } = await loadAdapter();
    setLocalApiPairingToken(null);

    await expect(localApiProcessor(input(), new AbortController().signal)).rejects.toThrow("HTTP 401");
    expect(fetchMock.mock.calls[0][1]?.headers).toBeUndefined();
  });

  it("transmits an invalid token only to the local API and surfaces no token value", async () => {
    const invalidToken = "invalid-synthetic-token";
    fetchMock.mockResolvedValue(Response.json({ detail: "Pairing required." }, { status: 401 }));
    const { localApiProcessor, setLocalApiPairingToken } = await loadAdapter();
    setLocalApiPairingToken(invalidToken);

    let errorText = "";
    try {
      await localApiProcessor(input(), new AbortController().signal);
    } catch (error) {
      errorText = error instanceof Error ? error.message : String(error);
    }

    expect(fetchMock.mock.calls[0][1]?.headers).toEqual({ "X-TrustExtract-Local-Token": invalidToken });
    expect(errorText).toContain("HTTP 401");
    expect(errorText).not.toContain(invalidToken);
  });
});
