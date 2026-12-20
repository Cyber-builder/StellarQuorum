import { AlbedoAdapter, type AlbedoIntent } from "./AlbedoAdapter";
import { DEFAULT_NETWORK_PASSPHRASE, MAINNET_PASSPHRASE } from "@/lib/env";

// Issue #480: Albedo connects and signs through its popup, and a user who
// closes or declines the popup lands in the adapter's rejected state.
//
// Issue #623: the network passed to Albedo must be derived from the configured
// network passphrase, not hard-coded.

const intent = (overrides: Partial<AlbedoIntent> = {}): AlbedoIntent => ({
  publicKey: jest.fn().mockResolvedValue({ pubkey: "GABC" }),
  tx: jest.fn().mockResolvedValue({ signed_envelope_xdr: "SIGNED" }),
  ...overrides,
});

describe("AlbedoAdapter", () => {
  it("is unavailable until the Albedo intent API is present", () => {
    expect(new AlbedoAdapter(() => undefined).isAvailable()).toBe(false);
    expect(new AlbedoAdapter(() => intent()).isAvailable()).toBe(true);
  });

  it("connects and signs on testnet", async () => {
    const api = intent();
    const adapter = new AlbedoAdapter(() => api, DEFAULT_NETWORK_PASSPHRASE);

    await expect(adapter.connect()).resolves.toBe("GABC");
    expect(adapter.isConnected()).toBe(true);
    await expect(adapter.signTransaction("XDR")).resolves.toBe("SIGNED");
    expect(api.tx).toHaveBeenCalledWith({ xdr: "XDR", network: "testnet", pubkey: "GABC" });

    adapter.disconnect();
    expect(adapter.isConnected()).toBe(false);
  });

  it("signs for public when configured with the mainnet passphrase", async () => {
    const api = intent();
    const adapter = new AlbedoAdapter(() => api, MAINNET_PASSPHRASE);

    await adapter.connect();
    await expect(adapter.signTransaction("XDR")).resolves.toBe("SIGNED");
    expect(api.tx).toHaveBeenCalledWith({ xdr: "XDR", network: "public", pubkey: "GABC" });
  });

  it("throws before calling Albedo when the passphrase is not supported", async () => {
    const api = intent();
    const adapter = new AlbedoAdapter(() => api, "Unknown Network ; January 2099");

    await adapter.connect();
    await expect(adapter.signTransaction("XDR")).rejects.toThrow(
      /Albedo only supports the public mainnet and the Stellar testnet/,
    );
    expect(api.tx).not.toHaveBeenCalled();
  });

  it("maps a cancelled popup to the rejected state", async () => {
    const cancelled = { code: -4, message: "Action request was rejected by the user" };
    const adapter = new AlbedoAdapter(
      () => intent({ publicKey: jest.fn().mockRejectedValue(cancelled), tx: jest.fn().mockRejectedValue(cancelled) }),
      DEFAULT_NETWORK_PASSPHRASE,
    );

    await expect(adapter.connect()).rejects.toThrow("Wallet connection was refused.");
    await expect(adapter.signTransaction("XDR")).rejects.toThrow("Wallet connection was refused.");
    expect(adapter.isConnected()).toBe(false);
  });
});
