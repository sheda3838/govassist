// Shared button styles, so every button in the app looks and behaves the same.
type Variant = "primary" | "secondary" | "ghost" | "danger" | "gold";
type Size = "sm" | "md";

const base =
  "inline-flex items-center justify-center gap-1.5 rounded-xl font-medium transition-colors " +
  "disabled:opacity-50 [&_svg]:shrink-0";
const sizes: Record<Size, string> = { sm: "px-3 py-1.5 text-sm", md: "px-4 py-2 text-sm" };
const variants: Record<Variant, string> = {
  primary: "bg-brand-700 text-white shadow-sm hover:bg-brand-800 disabled:hover:bg-brand-700",
  secondary: "border border-brand-200 bg-white text-brand-800 hover:border-brand-500 hover:bg-brand-50",
  ghost: "text-ink-muted hover:bg-brand-50 hover:text-brand-800",
  danger: "border border-danger/30 bg-white text-danger hover:bg-danger hover:text-white",
  gold: "bg-accent-400 text-brand-900 shadow-sm hover:bg-[#e0a400]",
};

export const button = (variant: Variant = "primary", size: Size = "md", extra = "") =>
  `${base} ${sizes[size]} ${variants[variant]} ${extra}`;
