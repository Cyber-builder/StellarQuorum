import { act, fireEvent, render, screen } from "@testing-library/react";
import WalletProvider, { useWallet } from "./WalletProvider";

// Issue #622: WalletProvider tests must not rely on window.freighter — that is
// the old broken interface. We mock getAvailableWallets() to inject a
// FreighterAdapter-shaped stub whose connect/signTransaction are plain jest fns.

jest.mock("../lib/wallets", () => ({
  getAvailableWallets: jest.fn(),
  getWalletAdapter: jest.fn(),
}));

import { getAvailableWallets, getWalletAdapter } from "../lib/wallets";

const ADDRESS = "GABCDEFGHIJKLMNOPQRSTUVWXYZ3XZK";

function makeAdapter(overrides: Partial<{
  connect: () => Promise<string>;
  disconnect: () => void;
}> = {}) {
  return {
    id: "freighter",
    name: "Freighter",
    isAvailable: () => true,
    isConnected: () => false,
    connect: jest.fn().mockResolvedValue(ADDRESS),
    disconnect: jest.fn(),
    signTransaction: jest.fn(),
    ...overrides,
  };
}

/** Surfaces the context the component under test exposes. */
function Probe() {
  const { address, pending, error, connect, disconnect } = useWallet();
  return (
    <div>
      <p data-testid="address">{address ?? "none"}</p>
      <p data-testid="pending">{String(pending)}</p>
      <p data-testid="error">{error ?? "none"}</p>
      <button onClick={connect}>connect</button>
      <button onClick={disconnect}>disconnect</button>
    </div>
  );
}

function renderProvider() {
  return render(
    <WalletProvider>
      <Probe />
    </WalletProvider>,
  );
}

const mockedGetAvailable = getAvailableWallets as jest.MockedFunction<typeof getAvailableWallets>;
const mockedGetAdapter = getWalletAdapter as jest.MockedFunction<typeof getWalletAdapter>;

afterEach(() => {
  jest.clearAllMocks();
});

describe("WalletProvider", () => {
  it("starts disconnected, so the preview prompts for a wallet", () => {
    const adapter = makeAdapter();
    mockedGetAvailable.mockReturnValue([adapter]);
    mockedGetAdapter.mockReturnValue(adapter);

    renderProvider();

    expect(screen.getByTestId("address")).toHaveTextContent("none");
  });

  it("exposes the address the extension returns after connecting", async () => {
    const adapter = makeAdapter();
    mockedGetAvailable.mockReturnValue([adapter]);
    mockedGetAdapter.mockReturnValue(adapter);

    renderProvider();

    await act(async () => {
      fireEvent.click(screen.getByText("connect"));
    });

    expect(screen.getByTestId("address")).toHaveTextContent(ADDRESS);
    expect(adapter.connect).toHaveBeenCalledTimes(1);
  });

  it("keeps the address across a client-side navigation", async () => {
    const adapter = makeAdapter();
    mockedGetAvailable.mockReturnValue([adapter]);
    mockedGetAdapter.mockReturnValue(adapter);

    const { rerender } = render(
      <WalletProvider>
        <p>proposal list</p>
        <Probe />
      </WalletProvider>,
    );

    await act(async () => {
      fireEvent.click(screen.getByText("connect"));
    });

    // The provider sits in the root layout, which the App Router keeps mounted
    // across navigation, so only the children below it are swapped.
    rerender(
      <WalletProvider>
        <p>proposal detail</p>
        <Probe />
      </WalletProvider>,
    );

    expect(screen.getByTestId("address")).toHaveTextContent(ADDRESS);
    // Still one prompt for one connection: navigating is not a reconnect.
    expect(adapter.connect).toHaveBeenCalledTimes(1);
  });

  it("clears the address on disconnect", async () => {
    const adapter = makeAdapter();
    mockedGetAvailable.mockReturnValue([adapter]);
    mockedGetAdapter.mockReturnValue(adapter);

    renderProvider();

    await act(async () => {
      fireEvent.click(screen.getByText("connect"));
    });
    expect(screen.getByTestId("address")).toHaveTextContent(ADDRESS);

    await act(async () => {
      fireEvent.click(screen.getByText("disconnect"));
    });

    expect(screen.getByTestId("address")).toHaveTextContent("none");
  });

  it("reports a missing extension instead of failing silently", async () => {
    mockedGetAvailable.mockReturnValue([]);

    renderProvider();

    await act(async () => {
      fireEvent.click(screen.getByText("connect"));
    });

    expect(screen.getByTestId("error")).toHaveTextContent(/no stellar wallet extension found/i);
    expect(screen.getByTestId("address")).toHaveTextContent("none");
  });

  it("reports a rejected connection and stays disconnected", async () => {
    const adapter = makeAdapter({
      connect: jest.fn().mockRejectedValue(new Error("User rejected")),
    });
    mockedGetAvailable.mockReturnValue([adapter]);
    mockedGetAdapter.mockReturnValue(adapter);

    renderProvider();

    await act(async () => {
      fireEvent.click(screen.getByText("connect"));
    });

    expect(screen.getByTestId("error")).toHaveTextContent("User rejected");
    expect(screen.getByTestId("address")).toHaveTextContent("none");
    expect(screen.getByTestId("pending")).toHaveTextContent("false");
  });

  it("clears a previous failure when the voter tries again", async () => {
    const connect = jest
      .fn()
      .mockRejectedValueOnce(new Error("User rejected"))
      .mockResolvedValueOnce(ADDRESS);
    const adapter = makeAdapter({ connect });
    mockedGetAvailable.mockReturnValue([adapter]);
    mockedGetAdapter.mockReturnValue(adapter);

    renderProvider();

    await act(async () => {
      fireEvent.click(screen.getByText("connect"));
    });
    expect(screen.getByTestId("error")).toHaveTextContent("User rejected");

    await act(async () => {
      fireEvent.click(screen.getByText("connect"));
    });

    expect(screen.getByTestId("error")).toHaveTextContent("none");
    expect(screen.getByTestId("address")).toHaveTextContent(ADDRESS);
  });
});
