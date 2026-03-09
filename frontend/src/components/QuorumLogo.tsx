/**
 * Quorum logomark — a Q letterform whose tail branches into three
 * curved paths, each ending with a dot. The three dots represent
 * "quorum sensing": individual signals converging to trigger a
 * collective response.
 *
 * The branching fan is symmetric about the 45° diagonal.
 * Uses currentColor so the mark inherits its color from CSS context.
 */
export default function QuorumLogo({
  size = 28,
  className = "",
}: {
  size?: number;
  className?: string;
}) {
  return (
    <svg
      viewBox="0 0 48 48"
      width={size}
      height={size}
      fill="none"
      className={className}
      aria-hidden="true"
    >
      {/* Q body — bold circle */}
      <circle
        cx="18"
        cy="18"
        r="14"
        stroke="currentColor"
        strokeWidth="3.5"
        fill="none"
      />

      {/* Tail trunk — short diagonal from circle edge to fork point */}
      <line
        x1="27.9"
        y1="27.9"
        x2="32"
        y2="32"
        stroke="currentColor"
        strokeWidth="3.5"
        strokeLinecap="round"
      />

      {/* Upper branch — curves away from the diagonal axis */}
      <path
        d="M32 32 Q37 28 42 28"
        stroke="currentColor"
        strokeWidth="2.2"
        strokeLinecap="round"
        fill="none"
      />
      <circle cx="43.5" cy="28" r="2.6" fill="currentColor" />

      {/* Middle branch — continues straight along the diagonal */}
      <line
        x1="32"
        y1="32"
        x2="39"
        y2="39"
        stroke="currentColor"
        strokeWidth="2.2"
        strokeLinecap="round"
      />
      <circle cx="40.5" cy="40.5" r="2.6" fill="currentColor" />

      {/* Lower branch — mirrors upper, curves below the diagonal */}
      <path
        d="M32 32 Q28 37 28 42"
        stroke="currentColor"
        strokeWidth="2.2"
        strokeLinecap="round"
        fill="none"
      />
      <circle cx="28" cy="43.5" r="2.6" fill="currentColor" />
    </svg>
  );
}
