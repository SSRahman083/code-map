import { pickupSlots, formatSlot } from "../lib/dates";

export function PickupPicker({ day, value, onChange }: { day: Date; value?: string; onChange: (iso: string) => void }) {
  return (
    <div className="slots">
      {pickupSlots(day).map((s) => (
        <button key={s.toISOString()} aria-pressed={value === s.toISOString()} onClick={() => onChange(s.toISOString())}>
          {formatSlot(s)}
        </button>
      ))}
    </div>
  );
}
