import { PROPOSAL_LIMITS, utf8ByteLength, validateProposalText } from "./proposal-limits";

describe("proposal text limits", () => {
  it("counts UTF-8 bytes, not characters", () => {
    expect(utf8ByteLength("abc")).toBe(3);
    expect(utf8ByteLength("é")).toBe(2);
    expect(utf8ByteLength("🚀")).toBe(4);
  });

  it("accepts a title exactly at the byte limit", () => {
    expect(validateProposalText("x".repeat(PROPOSAL_LIMITS.titleMaxBytes), "body")).toEqual([]);
  });

  it("rejects a title one byte over the limit", () => {
    expect(validateProposalText("x".repeat(PROPOSAL_LIMITS.titleMaxBytes + 1), "body")).toEqual(["titleTooLong"]);
  });

  it("rejects a multi-byte title that is short in characters", () => {
    // 51 rockets are 51 characters but 204 bytes.
    expect(validateProposalText("🚀".repeat(51), "body")).toEqual(["titleTooLong"]);
  });

  it("rejects empty and whitespace-only titles", () => {
    expect(validateProposalText("", "body")).toEqual(["emptyTitle"]);
    expect(validateProposalText("   ", "body")).toEqual(["emptyTitle"]);
  });

  it("rejects a description over the byte limit", () => {
    expect(validateProposalText("Title", "x".repeat(PROPOSAL_LIMITS.descriptionMaxBytes))).toEqual([]);
    expect(validateProposalText("Title", "x".repeat(PROPOSAL_LIMITS.descriptionMaxBytes + 1))).toEqual(["descriptionTooLong"]);
  });
});
