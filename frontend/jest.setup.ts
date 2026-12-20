import "@testing-library/jest-dom";
import { TextDecoder, TextEncoder } from "util";

// jest-environment-jsdom 29 does not expose TextEncoder, which the browser and
// Node both provide. lib/proposal-limits.ts uses it to count UTF-8 bytes.
Object.assign(globalThis, { TextEncoder: globalThis.TextEncoder ?? TextEncoder, TextDecoder: globalThis.TextDecoder ?? TextDecoder });
