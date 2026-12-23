export function BrandWordmark({ className = "h-7 w-auto" }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 132 32"
      role="img"
      aria-label="Rumzhi"
      className={className}
    >
      <title>Rumzhi</title>
      <rect x="0" y="3" width="26" height="26" rx="7" fill="#0f172a" />
      <text
        x="13"
        y="21"
        textAnchor="middle"
        fill="#38bdf8"
        fontFamily="system-ui, -apple-system, 'Segoe UI', sans-serif"
        fontSize="13"
        fontWeight="800"
      >
        R
      </text>
      <text
        x="34"
        y="23"
        fill="currentColor"
        fontFamily="system-ui, -apple-system, 'Segoe UI', sans-serif"
        fontSize="20"
        fontWeight="800"
        letterSpacing="0.6"
      >
        RUMழி
      </text>
    </svg>
  );
}
