import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { generateInCloud } from "../src/ai/cloudInference";
import type { V1ExtractionRequest } from "../src/types/contracts";

const firebase = vi.hoisted(() => ({
  initialize: vi.fn(), ai: vi.fn(), getToken: vi.fn(), model: vi.fn(), generate: vi.fn(),
  configurationError: vi.fn(),
}));
vi.mock("firebase/ai", () => ({ getGenerativeModel: firebase.model }));
vi.mock("firebase/app-check", () => ({ getToken: firebase.getToken }));
vi.mock("../src/config/firebase", () => ({
  getFirebaseConfigurationError: firebase.configurationError,
  getFirebaseClients: firebase.initialize,
  getFirebaseAI: firebase.ai,
}));

const payload: V1ExtractionRequest = {
  schema_version: "1.0", document_id: "offline-cv", document_type: "cv", language: "en",
  anonymized_text: "[GIVENNAME_1] [SURNAME_1], graduation [DATE_1], contact [EMAIL_1].",
};
const payloads: V1ExtractionRequest[] = [];
let respond: () => string;

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>(done => { resolve = done; });
  return { promise, resolve };
}

beforeEach(() => {
  vi.resetAllMocks();
  payloads.length = 0;
  respond = () => JSON.stringify({ status: "success", extracted_fields: {
    candidate: "[GIVENNAME_1] [SURNAME_1]", skills: ["Python"],
  }, warnings: [] });
  firebase.configurationError.mockReturnValue(undefined);
  firebase.initialize.mockReturnValue({ appCheck: {} });
  firebase.ai.mockReturnValue({ name: "mock Firebase AI" });
  firebase.getToken.mockResolvedValue({ token: "offline-test-token" });
  firebase.model.mockReturnValue({ generateContent: firebase.generate });
  firebase.generate.mockImplementation(async (input: string) => {
    payloads.push(JSON.parse(input) as V1ExtractionRequest);
    return { response: { text: respond } };
  });
});
afterEach(() => vi.unstubAllGlobals());

describe("Firebase AI Logic extraction", () => {
  it("sends only an approved V1 payload after App Check", async () => {
    const result = await generateInCloud(payload, false);
    expect(result).toMatchObject({
      document_id: payload.document_id, document_type: "cv", status: "success",
      inference_source: "firebase_ai_in_cloud",
    });
    expect(payloads).toEqual([payload]);
    expect(firebase.getToken).toHaveBeenCalledOnce();
  });

  it("removes malformed, invented, and incompatible placeholders", async () => {
    respond = () => JSON.stringify({ status: "success", warnings: [], extracted_fields: {
      candidate: "[GIVENNAME_1] [SURNAME_1]", email: "[EMAIL_2]", phone: "[EMAIL_1]",
      skills: ["Python", "[DATE_1"],
    } });
    const result = await generateInCloud(payload, false);
    expect(result.status).toBe("partial");
    expect(result.extracted_fields).toMatchObject({
      candidate: "[GIVENNAME_1] [SURNAME_1]", email: null, phone: null, skills: ["Python"],
    });
  });

  it.each([
    ["raw content", "invalid JSON"],
    ['{"status":"success","warnings":[],"extracted_fields":{"skills":true}}', "invalid structured extraction"],
  ])("rejects malformed output without exposing model text", async (body, message) => {
    respond = () => body;
    await expect(generateInCloud(payload, false)).rejects.toThrow(message);
    await expect(generateInCloud(payload, false)).rejects.not.toThrow("raw content");
  });

  it("fails closed for raw data, invalid V1, missing Firebase, or failed App Check", async () => {
    await expect(generateInCloud({ ...payload, originalText: "raw" } as V1ExtractionRequest, false)).rejects.toThrow("invalid V1");
    await expect(generateInCloud(payload, true)).rejects.toThrow("Raw confidential content");
    expect(firebase.initialize).not.toHaveBeenCalled();
    firebase.configurationError.mockReturnValue("Firebase Web/App Check configuration is incomplete. Set VITE_FIREBASE_API_KEY.");
    await expect(generateInCloud(payload, false)).rejects.toThrow("VITE_FIREBASE_API_KEY");
    expect(firebase.initialize).not.toHaveBeenCalled();
    firebase.configurationError.mockReturnValue(undefined);
    firebase.getToken.mockRejectedValue(new Error("private attestation details"));
    await expect(generateInCloud(payload, false)).rejects.toThrow("App Check could not obtain a valid token");
    expect(firebase.model).not.toHaveBeenCalled();
    expect(firebase.generate).not.toHaveBeenCalled();
  });

  it("does not infer after the request is canceled during App Check", async () => {
    const token = deferred<{ token: string }>();
    firebase.getToken.mockReturnValue(token.promise);
    const controller = new AbortController();
    const extraction = generateInCloud(payload, false, controller.signal);
    controller.abort();
    token.resolve({ token: "offline-test-token" });
    await expect(extraction).rejects.toMatchObject({ name: "AbortError" });
    expect(firebase.model).not.toHaveBeenCalled();
    expect(firebase.generate).not.toHaveBeenCalled();
  });

  it.each([[403, "denied access"], [404, "model is unavailable"], [429, "quota or rate limit"]])(
    "handles Firebase HTTP status %i", async (status, message) => {
      firebase.generate.mockRejectedValue({ customErrorData: { status }, message: "private SDK details" });
      await expect(generateInCloud(payload, false)).rejects.toThrow(String(message));
    },
  );
});
