export function EmptyNoShortages() {
  return (
    <svg viewBox="0 0 140 100" className="h-24 w-32" aria-hidden="true">
      <circle cx="70" cy="50" r="40" fill="var(--ms-mint-soft)" />
      <rect
        x="42"
        y="36"
        width="56"
        height="26"
        rx="13"
        fill="var(--ms-surface)"
        stroke="var(--ms-safe-text)"
        strokeWidth="2"
      />
      <circle cx="86" cy="49" r="9" fill="var(--ms-safe-text)" />
      <path
        d="M 82 49 L 85 52 L 91 46"
        fill="none"
        stroke="var(--ms-on-forest)"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

export function EmptyNoTransfers() {
  return (
    <svg viewBox="0 0 140 100" className="h-24 w-32" aria-hidden="true">
      <circle cx="70" cy="50" r="40" fill="var(--ms-sky-soft)" />
      <path
        d="M 38 56 Q 70 28 102 56"
        fill="none"
        stroke="var(--ms-forest)"
        strokeWidth="2.5"
        strokeDasharray="4 4"
        strokeLinecap="round"
      />
      <circle cx="38" cy="56" r="8" fill="var(--ms-surface)" stroke="var(--ms-forest)" strokeWidth="2" />
      <circle cx="102" cy="56" r="8" fill="var(--ms-lime)" stroke="var(--ms-forest)" strokeWidth="2" />
    </svg>
  );
}

export function EmptyNoSearchResults() {
  return (
    <svg viewBox="0 0 140 100" className="h-24 w-32" aria-hidden="true">
      <circle cx="70" cy="50" r="40" fill="var(--ms-peach-soft)" />
      <circle
        cx="64"
        cy="46"
        r="16"
        fill="var(--ms-surface)"
        stroke="var(--ms-forest)"
        strokeWidth="2.5"
      />
      <line
        x1="76"
        y1="58"
        x2="92"
        y2="74"
        stroke="var(--ms-forest)"
        strokeWidth="3.5"
        strokeLinecap="round"
      />
    </svg>
  );
}
