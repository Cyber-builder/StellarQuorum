/**
 * Proposal text limits enforced by the governance contract.
 *
 * These mirror `MAX_TITLE_LENGTH` and `MAX_DESCRIPTION_LENGTH` in
 * contracts/governance/src/lib.rs, which reject a proposal with
 * `TitleTooLong`, `DescriptionTooLong` or `EmptyTitle`. Keep both in step: the
 * contract is the authority, and these only let the form catch the error
 * before the proposer signs.
 *
 * The contract measures length in bytes of the UTF-8 encoding, not in
 * characters, so a title of 100 emoji is already over the limit.
 */
export const PROPOSAL_LIMITS = {
  /** `MAX_TITLE_LENGTH` in contracts/governance/src/lib.rs. */
  titleMaxBytes: 200,
  /** `MAX_DESCRIPTION_LENGTH` in contracts/governance/src/lib.rs. */
  descriptionMaxBytes: 10_000,
} as const;

const encoder = new TextEncoder();

/** Length of `value` in UTF-8 bytes, as the contract counts it. */
export function utf8ByteLength(value: string): number {
  return encoder.encode(value).length;
}

export type ProposalTextError = "emptyTitle" | "titleTooLong" | "descriptionTooLong";

/**
 * The contract errors this title and description would trigger, in the order
 * the contract checks them. An empty array means the text is accepted.
 */
export function validateProposalText(title: string, description: string): ProposalTextError[] {
  const errors: ProposalTextError[] = [];
  if (title.trim().length === 0) errors.push("emptyTitle");
  if (utf8ByteLength(title) > PROPOSAL_LIMITS.titleMaxBytes) errors.push("titleTooLong");
  if (utf8ByteLength(description) > PROPOSAL_LIMITS.descriptionMaxBytes) errors.push("descriptionTooLong");
  return errors;
}
