/**
 * The GovAssist robot from the logo, drawn as SVG so it stays sharp at any size.
 * `mood="think"` blinks and floats (used while loading); `"still"` doesn't move.
 */
export function Mascot({
  size = 40,
  mood = "still",
  className = "",
}: {
  size?: number;
  mood?: "still" | "think";
  className?: string;
}) {
  const thinking = mood === "think";
  return (
    <svg
      viewBox="0 0 64 64"
      width={size}
      height={size}
      aria-hidden
      className={`${thinking ? "motion-safe:animate-float" : ""} ${className}`}
    >
      <path d="M41 13 45 5" stroke="#0b2463" strokeWidth="3" strokeLinecap="round" />
      <circle
        cx="45.5"
        cy="4.5"
        r="3"
        className={thinking ? "fill-accent-400 motion-safe:animate-pulse" : "fill-brand-900"}
      />
      <rect x="3" y="25" width="9" height="18" rx="4.5" fill="#1d56c9" />
      <rect x="52" y="25" width="9" height="18" rx="4.5" fill="#1d56c9" />
      <rect x="8" y="11" width="48" height="46" rx="21" fill="#fff" stroke="#0b2463" strokeWidth="3" />
      <rect x="14" y="20" width="36" height="27" rx="13" fill="#0b2463" />
      <g
        fill="none"
        stroke="#6fd3f5"
        strokeWidth="3.2"
        strokeLinecap="round"
        className={thinking ? "motion-safe:animate-blink" : ""}
        style={{ transformOrigin: "32px 30px", transformBox: "view-box" }}
      >
        <path d="M20.5 32q4.5-5.5 9 0M34.5 32q4.5-5.5 9 0" />
      </g>
      <path d="M27.5 38.5q4.5 3.5 9 0" fill="none" stroke="#6fd3f5" strokeWidth="3.2" strokeLinecap="round" />
    </svg>
  );
}

/** Brand mark for the header: the robot with the name, as in the logo. */
export function Logo() {
  return (
    <span className="flex items-center gap-2">
      <Mascot size={36} />
      <span className="text-lg leading-none font-extrabold tracking-tight">
        <span className="text-brand-900">Gov</span>
        <span className="text-brand-600">Assist</span>
      </span>
    </span>
  );
}
