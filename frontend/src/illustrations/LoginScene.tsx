export function LoginScene() {
  return (
    <svg
      viewBox="0 0 360 240"
      className="h-auto w-full max-w-[340px]"
      aria-hidden="true"
    >
      <circle
        cx="180"
        cy="120"
        r="96"
        fill="var(--ms-on-forest)"
        fillOpacity="0.06"
      />
      <circle
        cx="180"
        cy="120"
        r="68"
        fill="none"
        stroke="var(--ms-on-forest)"
        strokeOpacity="0.2"
        strokeWidth="1.5"
        strokeDasharray="5 5"
      />

      {/* Network routes */}
      <path
        d="M 80 150 Q 180 48 282 114"
        fill="none"
        stroke="var(--ms-lime)"
        strokeWidth="3"
        strokeLinecap="round"
      />
      <path
        d="M 80 150 Q 182 190 282 114"
        fill="none"
        stroke="var(--ms-on-forest)"
        strokeOpacity="0.35"
        strokeWidth="2"
        strokeDasharray="4 4"
      />

      {/* Central pill */}
      <g transform="translate(148 96) rotate(-12)">
        <rect
          x="0"
          y="0"
          width="66"
          height="28"
          rx="14"
          fill="var(--ms-on-forest)"
        />
        <rect
          x="33"
          y="2"
          width="31"
          height="24"
          rx="12"
          fill="var(--ms-lime)"
        />
      </g>

      {/* Nodes */}
      <circle cx="80" cy="150" r="14" fill="var(--ms-on-forest)" />
      <circle cx="80" cy="150" r="6" fill="var(--ms-forest)" />

      <circle cx="282" cy="114" r="14" fill="var(--ms-lime)" />
      <circle cx="282" cy="114" r="6" fill="var(--ms-forest)" />

      <circle cx="180" cy="54" r="10" fill="var(--ms-on-forest)" fillOpacity="0.85" />
    </svg>
  );
}
