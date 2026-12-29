export interface LoadingSplashProps {
  /** Full-viewport splash for initial load/refresh; false for inline route loading. */
  fullscreen?: boolean;
  /** Fades out the fullscreen splash smoothly once the app is ready. */
  exiting?: boolean;
  className?: string;
}

/**
 * Calligraphic stroke-draw loading splash using the full rumழி wordmark.
 * Draws the outlines of "rum" then "ழி", fills solid ink, and traces a curved
 * underline beneath. Falls back to the static filled wordmark under
 * prefers-reduced-motion.
 */
export function LoadingSplash({
  fullscreen = false,
  exiting = false,
  className = "",
}: LoadingSplashProps) {
  return (
    <div
      role="status"
      aria-live="polite"
      aria-label="Loading Rumzhi"
      aria-hidden={exiting || undefined}
      className={`flex items-center justify-center ${
        fullscreen
          ? `rz-splash-overlay fixed inset-0 min-h-screen w-full px-6${exiting ? " rz-splash-exiting" : ""}`
          : "min-h-[16rem] w-full py-12"
      } ${className}`.trim()}
      style={
        fullscreen
          ? {
              backgroundColor: "var(--rz-bg)",
              backgroundImage: "var(--rz-bg-glow)",
              zIndex: "var(--rz-z-toast)",
            }
          : undefined
      }
    >
      <svg
        viewBox="0 0 300 94"
        className={
          fullscreen
            ? "w-64 overflow-visible sm:w-72"
            : "w-48 overflow-visible"
        }
        aria-hidden="true"
      >
        <g transform="translate(150 48) skewX(-10) translate(-150 -48)">
          <text
            x="150"
            y="60"
            textAnchor="middle"
            fontSize="44"
            className="rz-splash-text"
          >
            <tspan className="rz-splash-stroke rz-splash-latin">rum</tspan>
            <tspan className="rz-splash-stroke rz-splash-tamil">ழி</tspan>
          </text>
        </g>
        <path
          d="M 28 73 Q 150 80 272 71"
          fill="none"
          strokeWidth="2.5"
          strokeLinecap="round"
          className="rz-splash-underline"
        />
      </svg>
    </div>
  );
}
