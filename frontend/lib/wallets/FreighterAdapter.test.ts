import { FreighterAdapter, FREIGHTER_ERROR_CODES, type FreighterApi } from "./FreighterAdapter";
import { DEFAULT_NETWORK_PASSPHRASE } from "@/lib/env";

// Issue #622: FreighterAdapter must call @stellar/freighter-api (via the SDK),
// not window.freighter. The API is injected as a constructor parameter so tests
// supply plain mocks without touching window or mocking a module import.

function api(overrides: Partial<FreighterApi> = {}): FreighterApi {
  return {
    getAddress: jest.fn().mockResolvedValue("GFREIGHTER"),
    sign: jest.fn().mockResolvedValue("SIGNED_XDR"),
    ...overrides,
  };
}

function getApi(a: FreighterApi): () => Promise<FreighterApi> {
  return () => Promise.resolve(a);
}

describe("FreighterAdapter", () => {
  describe("isAvailable", () => {
    afterEach(() => {
      delete (window as { freighter?: unknown }).freighter;
    });

    it("returns false when window.freighter is absent", () => {
      expect(new FreighterAdapter().isAvailable()).toBe(false);
    });

    it("returns true when the extension has injected window.freighter", () => {
      (window as { freighter?: unknown }).freighter = {};
      expect(new FreighterAdapter().isAvailable()).toBe(true);
    });
  });

  it("connects and returns the address from the API", async () => {
    const a = api();
    const adapter = new FreighterAdapter(getApi(a), DEFAULT_NETWORK_PASSPHRASE);

    await expect(adapter.connect()).resolves.toBe("GFREIGHTER");
    expect(adapter.isConnected()).toBe(true);
    expect(a.getAddress).toHaveBeenCalledTimes(1);
  });

  it("signs using the configured network passphrase", async () => {
    const a = api();
    const adapter = new FreighterAdapter(getApi(a), DEFAULT_NETWORK_PASSPHRASE);

    await adapter.connect();
    await expect(adapter.signTransaction("RAW_XDR")).resolves.toBe("SIGNED_XDR");
    expect(a.sign).toHaveBeenCalledWith("RAW_XDR", DEFAULT_NETWORK_PASSPHRASE);
  });

  it("clears the address on disconnect", async () => {
    const adapter = new FreighterAdapter(getApi(api()), DEFAULT_NETWORK_PASSPHRASE);

    await adapter.connect();
    expect(adapter.isConnected()).toBe(true);

    adapter.disconnect();
    expect(adapter.isConnected()).toBe(false);
  });

  describe("error mapping", () => {
    it("maps NOT_INSTALLED to the no-wallet message", async () => {
      const a = api({
        getAddress: jest.fn().mockRejectedValue({ code: FREIGHTER_ERROR_CODES.NOT_INSTALLED }),
      });
      const adapter = new FreighterAdapter(getApi(a), DEFAULT_NETWORK_PASSPHRASE);

      await expect(adapter.connect()).rejects.toThrow(
        /No Stellar wallet extension found/,
      );
    });

    it("maps LOCKED to the locked message", async () => {
      const a = api({
        getAddress: jest.fn().mockRejectedValue({ code: FREIGHTER_ERROR_CODES.LOCKED }),
      });
      const adapter = new FreighterAdapter(getApi(a), DEFAULT_NETWORK_PASSPHRASE);

      await expect(adapter.connect()).rejects.toThrow(/locked/i);
    });

    it("maps ACCESS_DENIED to the access-denied message", async () => {
      const a = api({
        getAddress: jest.fn().mockRejectedValue({ code: FREIGHTER_ERROR_CODES.ACCESS_DENIED }),
      });
      const adapter = new FreighterAdapter(getApi(a), DEFAULT_NETWORK_PASSPHRASE);

      await expect(adapter.connect()).rejects.toThrow(/connection was not granted/i);
    });

    it("maps SIGNING_REJECTED to the signing-rejected message", async () => {
      const a = api({
        sign: jest.fn().mockRejectedValue({ code: FREIGHTER_ERROR_CODES.SIGNING_REJECTED }),
      });
      const adapter = new FreighterAdapter(getApi(a), DEFAULT_NETWORK_PASSPHRASE);

      await adapter.connect();
      await expect(adapter.signTransaction("XDR")).rejects.toThrow(/rejected in Freighter/i);
    });

    it("forwards the message from an unrecognised Error", async () => {
      const a = api({
        getAddress: jest.fn().mockRejectedValue(new Error("some internal Freighter failure")),
      });
      const adapter = new FreighterAdapter(getApi(a), DEFAULT_NETWORK_PASSPHRASE);

      await expect(adapter.connect()).rejects.toThrow("some internal Freighter failure");
    });
  });
});
