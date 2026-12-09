import { Car, IdCard, Landmark, Plane, ScrollText, ShieldCheck } from "lucide-react";

const ICONS: Record<string, typeof Landmark> = {
  passport: Plane,
  nic: IdCard,
  "birth-certificate": ScrollText,
  "driving-licence": Car,
  "police-clearance": ShieldCheck,
};

/** A recognisable icon per service (a government building for any new one). */
export function ServiceIcon({ slug, className = "h-5 w-5" }: { slug: string; className?: string }) {
  const Icon = ICONS[slug] ?? Landmark;
  return <Icon aria-hidden className={className} />;
}
