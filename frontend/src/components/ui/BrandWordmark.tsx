interface BrandWordmarkProps {
  className?: string;
  sizePx?: number;
}

/**
 * Brand wordmark rendered as plain text ("rum" + Tamil "ழி") with skewX(-10deg)
 * and brand-purple Tamil glyph via CSS tokens. Accessible name is plain "Rumzhi".
 * Swap --rz-font-wordmark-latin and --rz-font-wordmark-tamil in tokens.css later
 * to adopt custom fonts without changing this component API.
 */
export function BrandWordmark({ className = "", sizePx = 18 }: BrandWordmarkProps) {
  return (
    <span
      role="img"
      aria-label="Rumzhi"
      className={`rz-wordmark ${className}`}
      style={{ fontSize: `${sizePx}px` }}
    >
      <span className="rz-wordmark-latin" aria-hidden="true">
        rum
      </span>
      <span className="rz-wordmark-tamil" aria-hidden="true">
        ழி
      </span>
    </span>
  );
}
