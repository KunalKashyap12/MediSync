import { Snowflake } from "lucide-react";

import { COPY } from "../lib/copy";
import type { MedicineOut } from "../types/domain";
import { Chip } from "./ui";

interface MedicineNameProps {
  name: string;
  medicine?: Pick<MedicineOut, "cold_chain" | "demo_tag">;
}

export function MedicineName({ name, medicine }: MedicineNameProps) {
  return (
    <span className="inline-flex flex-wrap items-center gap-1.5">
      <span className="font-medium text-ink">{name}</span>
      {medicine?.cold_chain && (
        <span
          role="img"
          title={COPY.tooltips.coldChain}
          aria-label="Cold chain required"
          className="inline-flex items-center text-forest-text"
        >
          <Snowflake className="h-4 w-4" strokeWidth={1.5} aria-hidden="true" />
        </span>
      )}
      {medicine?.demo_tag && <Chip label={medicine.demo_tag} />}
    </span>
  );
}
