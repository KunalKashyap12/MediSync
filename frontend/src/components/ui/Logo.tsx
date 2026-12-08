interface MediSyncLogoProps {
  inverse?: boolean;
  size?: "sm" | "md";
}

export function MediSyncLogo({ inverse = false, size = "md" }: MediSyncLogoProps) {
  const strokeColor = inverse ? "var(--ms-on-forest)" : "var(--ms-ink)";
  const accentColor = inverse ? "var(--ms-lime)" : "var(--ms-forest-text)";
  const dims = size === "sm" ? "h-7 w-7" : "h-8 w-8";

  return (
    <svg
      viewBox="0 0 48 56"
      className={`${dims} shrink-0`}
      aria-hidden="true"
    >
      {/* Leaf curving over top-left of capsule */}
      <path
        d="M12 25 C11 13, 18 5, 34 6 C29 12, 22 14, 15 21 C18 15, 24 11, 31 9 C24 12, 17 17, 12 25 Z"
        fill={accentColor}
      />
      <path
        d="M12 25 C12 13, 20 6, 35 6 C30 13, 21 15, 13 25 Z"
        fill={accentColor}
      />

      {/* Capsule outline (bottom U + right shoulder) */}
      <path
        d="M14 27 L14 35 A10 10 0 0 0 34 35 L34 21 A10 10 0 0 0 31.2 14"
        fill="none"
        stroke={strokeColor}
        strokeWidth="3.5"
        strokeLinecap="round"
        strokeLinejoin="round"
      />

      {/* Center capsule divider */}
      <line
        x1="14"
        y1="27"
        x2="34"
        y2="27"
        stroke={strokeColor}
        strokeWidth="3.5"
        strokeLinecap="round"
      />

      {/* Medicine granules inside lower half */}
      <circle cx="24" cy="33" r="2.2" fill={accentColor} />
      <circle cx="19.5" cy="35.5" r="1.5" fill={accentColor} />
      <circle cx="29" cy="37.5" r="1.9" fill={accentColor} />
      <circle cx="22.5" cy="38.5" r="1.4" fill={accentColor} />
      <circle cx="25.5" cy="41" r="1.3" fill={accentColor} />
      <circle cx="20.5" cy="40.5" r="1.1" fill={accentColor} />
    </svg>
  );
}
