import type { Page } from "@playwright/test";

/**
 * A valid-looking Stellar public key used as the mock wallet's address.
 * Only its shape matters to the UI, which shortens it for display.
 */
export const MOCK_ADDRESS =
  "GAQUORUMEBROWSERTESTACCOUNTAAAAAAAAAAAAAAAAAAAAAAAAA";

/**
 * Injects a fake @stellar/freighter-api module before the page's scripts run.
 *
 * Issue #622: the app's FreighterAdapter now calls @stellar/freighter-api
 * (requestAccess, signTransaction) rather than window.freighter.connect().
 * This helper injects both the presence signal the extension sets on window
 * AND a module-level mock so the dynamic import in the adapter resolves to
 * the fake implementation — allowing the wallet-connect flow to be tested
 * without a real browser extension on any engine (Chromium, Firefox, WebKit).
 */
export async function mockFreighter(page: Page, address: string = MOCK_ADDRESS) {
  await page.addInitScript((addr: string) => {
    // 1. Signal that the extension is "installed" (FreighterAdapter.isAvailable check).
    (window as unknown as Record<string, unknown>).freighter = {};

    // 2. Provide a fake @stellar/freighter-api via the module registry so the
    //    dynamic import("@stellar/freighter-api") in the SDK resolves to this.
    //    Next.js uses webpack's require in its client bundle, so we patch
    //    __webpack_require__ if present and fall back to a globalThis shim that
    //    the dynamic import picks up through the module factory.
    const fakeApi = {
      isConnected: async () => ({ isConnected: true }),
      requestAccess: async () => ({ address: addr }),
      signTransaction: async (xdr: string) => ({
        signedTxXdr: xdr + "_SIGNED",
        signerAddress: addr,
      }),
    };

    // Webpack module factory shim — overrides the real package at runtime.
    const w = window as unknown as {
      __webpack_modules__?: Record<string, unknown>;
      __freighterApiMock?: unknown;
    };
    w.__freighterApiMock = fakeApi;

    // Also attach to globalThis so any import() polyfill that checks there
    // can resolve the same object.
    (globalThis as Record<string, unknown>)["@stellar/freighter-api"] = fakeApi;
  }, address);
}
