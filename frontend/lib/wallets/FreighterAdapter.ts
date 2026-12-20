import { WalletAdapter } from "./types";
import { t } from "@/lib/i18n";
import { getEnv } from "@/lib/env";

// Issue #622: the old adapter called window.freighter.connect() / .signTransaction(),
// which is not the API the Freighter extension injects. The real API is the
// @stellar/freighter-api package, exposed through @quorum/sdk/freighter so the
// frontend never takes a direct dependency on it.

/**
 * The two functions this adapter needs from @quorum/sdk/freighter.
 * Modelled as an injectable interface so unit tests can supply plain mocks
 * without loading the SDK or mocking a module import.
 */
export interface FreighterApi {
  getAddress(): Promise<string>;
  sign(xdr: string, networkPassphrase: string): Promise<string>;
}

/** FreighterErrorCode values re-exported from @quorum/sdk/freighter. */
export const FREIGHTER_ERROR_CODES = {
  NOT_INSTALLED: "NOT_INSTALLED",
  LOCKED: "LOCKED",
  ACCESS_DENIED: "ACCESS_DENIED",
  SIGNING_REJECTED: "SIGNING_REJECTED",
} as const;

type FreighterErrorCode = (typeof FREIGHTER_ERROR_CODES)[keyof typeof FREIGHTER_ERROR_CODES];

/** Maps SDK FreighterErrorCode values to translated UI strings. */
function messageForCode(code: string | undefined): string {
  switch (code as FreighterErrorCode) {
    case FREIGHTER_ERROR_CODES.NOT_INSTALLED:
      return t("nav.noWallet");
    case FREIGHTER_ERROR_CODES.LOCKED:
      return t("nav.freighterLocked");
    case FREIGHTER_ERROR_CODES.ACCESS_DENIED:
      return t("nav.freighterAccessDenied");
    case FREIGHTER_ERROR_CODES.SIGNING_REJECTED:
      return t("nav.freighterSigningRejected");
    default:
      return t("nav.refused");
  }
}

/** Turns any thrown value into a user-facing Error, mapping SDK error codes. */
function toError(cause: unknown): Error {
  if (cause && typeof cause === "object" && "code" in cause) {
    return new Error(messageForCode((cause as { code: string }).code));
  }
  if (cause instanceof Error) return new Error(cause.message);
  return new Error(t("nav.refused"));
}

/**
 * Builds the default FreighterApi by calling @quorum/sdk/freighter at runtime.
 * The dynamic import keeps the SDK out of the bundle for pages that never sign.
 */
async function loadSdkApi(): Promise<FreighterApi> {
  // Dynamic import so the SDK's optional @stellar/freighter-api peer dep is
  // only resolved on the browser path that actually attempts to sign.
  const { getFreighterAddress, signWithFreighter } = await import(
    // @ts-expect-error: untyped subpath until the SDK dist is built
    "@quorum/sdk/freighter"
  );
  return {
    getAddress: () => getFreighterAddress() as Promise<string>,
    sign: (xdr, networkPassphrase) =>
      (signWithFreighter(xdr, { networkPassphrase }) as Promise<{ signedXdr: string }>).then(
        (r) => r.signedXdr,
      ),
  };
}

export class FreighterAdapter implements WalletAdapter {
  id = "freighter";
  name = "Freighter";

  private publicKey: string | null = null;

  constructor(
    private readonly getApi: () => Promise<FreighterApi> = loadSdkApi,
    private readonly networkPassphrase: string = getEnv().networkPassphrase,
  ) {}

  /**
   * Synchronous availability check.
   *
   * The Freighter extension injects `window.freighter` as a presence signal.
   * We use that for the initial check only; all actual calls go through the
   * @stellar/freighter-api package loaded in `getApi()`.
   */
  isAvailable(): boolean {
    return typeof window !== "undefined" && "freighter" in window;
  }

  isConnected(): boolean {
    return this.publicKey !== null;
  }

  async connect(): Promise<string> {
    try {
      const api = await this.getApi();
      const address = await api.getAddress();
      this.publicKey = address;
      return address;
    } catch (cause) {
      throw toError(cause);
    }
  }

  disconnect(): void {
    this.publicKey = null;
  }

  async signTransaction(transaction: string): Promise<string> {
    try {
      const api = await this.getApi();
      return await api.sign(transaction, this.networkPassphrase);
    } catch (cause) {
      throw toError(cause);
    }
  }
}
