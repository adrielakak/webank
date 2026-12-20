// Pure geometric wordmark (zero sparkle/star icons).

interface AdastraLogoProps {
  compact?: boolean;
  variant?: "dark" | "light";
  className?: string;
}

export default function AdastraLogo({
  compact = false,
  variant = "dark",
  className = "",
}: AdastraLogoProps) {
  const isLight = variant === "light";
  return (
    <span className={`inline-flex items-center select-none ${className}`}>
      <span
        className={`text-[16px] font-semibold tracking-[-0.035em] transition-colors duration-200 ${
          isLight ? "text-[#111614]" : "text-[#F2F4F3]"
        }`}
      >
        {compact ? "A." : "Adastra"}
      </span>
    </span>
  );
}
