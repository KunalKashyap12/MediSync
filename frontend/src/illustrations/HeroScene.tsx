export function HeroScene() {
  return (
    <div className="relative overflow-hidden rounded-card border border-line/70 bg-surface/80 p-4 shadow-float sm:p-5">
      <svg
        viewBox="0 0 420 270"
        className="h-auto w-full"
        role="img"
        aria-label="Illustration of hospital medicine bottles, cold-chain supply box, and capsules"
      >
        {/* Soft mint backdrop shapes */}
        <rect x="0" y="0" width="420" height="270" rx="20" fill="var(--ms-mint-soft)" fillOpacity="0.65" />
        <circle cx="315" cy="90" r="88" fill="var(--ms-lime-soft)" fillOpacity="0.85" />
        <circle cx="115" cy="195" r="72" fill="var(--ms-sky-soft)" fillOpacity="0.85" />

        {/* Ground shadow */}
        <ellipse cx="215" cy="218" rx="145" ry="14" fill="var(--ms-forest)" fillOpacity="0.08" />

        {/* Cold-chain medical box (left-center) */}
        <g transform="translate(66 96)">
          <rect
            x="0"
            y="18"
            width="126"
            height="98"
            rx="18"
            fill="var(--ms-surface)"
            stroke="var(--ms-forest)"
            strokeWidth="2.5"
          />
          <rect
            x="-4"
            y="6"
            width="134"
            height="24"
            rx="10"
            fill="var(--ms-forest)"
          />
          {/* Handle */}
          <path
            d="M44 6 V-2 A8 8 0 0 1 52 -10 H74 A8 8 0 0 1 82 -2 V6"
            fill="none"
            stroke="var(--ms-forest)"
            strokeWidth="3"
            strokeLinecap="round"
          />
          {/* Medical cross badge on box */}
          <circle cx="63" cy="68" r="22" fill="var(--ms-mint-soft)" />
          <rect x="59" y="55" width="8" height="26" rx="3" fill="var(--ms-forest-text)" />
          <rect x="50" y="64" width="26" height="8" rx="3" fill="var(--ms-forest-text)" />
        </g>

        {/* Tall prescription bottle (center-right) */}
        <g transform="translate(214 64)">
          <rect
            x="16"
            y="0"
            width="46"
            height="16"
            rx="6"
            fill="var(--ms-lime)"
            stroke="var(--ms-forest)"
            strokeWidth="2.5"
          />
          <rect
            x="6"
            y="16"
            width="66"
            height="132"
            rx="18"
            fill="var(--ms-surface)"
            stroke="var(--ms-forest)"
            strokeWidth="2.5"
          />
          <rect
            x="16"
            y="44"
            width="46"
            height="68"
            rx="10"
            fill="var(--ms-sky-soft)"
          />
          <line x1="25" y1="62" x2="53" y2="62" stroke="var(--ms-forest)" strokeWidth="3" strokeLinecap="round" />
          <line x1="25" y1="76" x2="47" y2="76" stroke="var(--ms-forest-text)" strokeOpacity="0.6" strokeWidth="3" strokeLinecap="round" />
          <line x1="25" y1="90" x2="42" y2="90" stroke="var(--ms-forest-text)" strokeOpacity="0.4" strokeWidth="3" strokeLinecap="round" />
        </g>

        {/* Small vaccine vial (front right) */}
        <g transform="translate(302 128)">
          <rect
            x="10"
            y="0"
            width="32"
            height="12"
            rx="4"
            fill="var(--ms-forest)"
          />
          <rect
            x="4"
            y="12"
            width="44"
            height="72"
            rx="12"
            fill="var(--ms-surface)"
            stroke="var(--ms-forest)"
            strokeWidth="2.5"
          />
          <rect
            x="10"
            y="42"
            width="32"
            height="34"
            rx="7"
            fill="var(--ms-mint-soft)"
          />
          <circle cx="26" cy="59" r="6" fill="var(--ms-lime)" stroke="var(--ms-forest)" strokeWidth="2" />
        </g>

        {/* Clean two-tone capsule (foreground) */}
        <g transform="translate(178 190) rotate(-12)">
          <rect
            x="0"
            y="0"
            width="58"
            height="24"
            rx="12"
            fill="var(--ms-surface)"
            stroke="var(--ms-forest)"
            strokeWidth="2.5"
          />
          <rect x="29" y="2" width="27" height="20" rx="10" fill="var(--ms-lime)" />
        </g>
      </svg>
    </div>
  );
}
