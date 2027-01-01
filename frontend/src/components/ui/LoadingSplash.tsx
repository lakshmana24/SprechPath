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
        {/* Temporary New Year celebration — remove after New Year */}
        {fullscreen && (
          <g className="rz-ny-sparkles" aria-hidden="true">
            <circle cx="24" cy="24" r="3" fill="#f59e0b" className="rz-ny-dot" style={{ animationDelay: "0ms" }} />
            <circle cx="278" cy="20" r="3.5" fill="#ec4899" className="rz-ny-dot" style={{ animationDelay: "120ms" }} />
            <circle cx="52" cy="10" r="2.5" fill="#7c3aed" className="rz-ny-dot" style={{ animationDelay: "220ms" }} />
            <circle cx="248" cy="12" r="2.5" fill="#10b981" className="rz-ny-dot" style={{ animationDelay: "80ms" }} />
            <circle cx="14" cy="60" r="2.5" fill="#3b82f6" className="rz-ny-dot" style={{ animationDelay: "180ms" }} />
            <circle cx="286" cy="58" r="3" fill="#f59e0b" className="rz-ny-dot" style={{ animationDelay: "260ms" }} />
            <circle cx="95" cy="6" r="2" fill="#ec4899" className="rz-ny-dot" style={{ animationDelay: "300ms" }} />
            <circle cx="205" cy="8" r="2" fill="#f59e0b" className="rz-ny-dot" style={{ animationDelay: "150ms" }} />
            <text
              x="150"
              y="96"
              textAnchor="middle"
              fontSize="11"
              fontWeight="600"
              fill="var(--rz-brand-text)"
              className="rz-ny-label"
            >
              ✨ Happy New Year 2027 ✨
            </text>
          </g>
        )}
      </svg>
    </div>
  );
}
