import { CATALOGUE_GROUPS, type CatalogueGroup } from "@/lib/marketing";

export function CatalogueFilter({
  value,
  onChange,
}: {
  value: CatalogueGroup | "All";
  onChange: (next: CatalogueGroup | "All") => void;
}) {
  const options: Array<CatalogueGroup | "All"> = ["All", ...CATALOGUE_GROUPS];
  return (
    <div className="flex flex-wrap gap-2">
      {options.map((option) => (
        <button
          key={option}
          type="button"
          onClick={() => onChange(option)}
          className={`rounded-full border px-3 py-1.5 text-xs font-semibold ${
            value === option
              ? "border-[#10662A] bg-[#10662A] text-white"
              : "border-[#d8ecdd] bg-white text-[#390A5D]"
          }`}
        >
          {option}
        </button>
      ))}
    </div>
  );
}
