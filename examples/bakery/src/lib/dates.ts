/** The bakery opens at 7:00 and the last pickup slot starts at 17:30. */
export const OPEN_HOUR = 7;
export const LAST_SLOT_HOUR = 17.5;

/** Every 30-minute pickup slot for a given day. */
export function pickupSlots(day: Date): Date[] {
  const slots: Date[] = [];
  for (let h = OPEN_HOUR; h <= LAST_SLOT_HOUR; h += 0.5) {
    const d = new Date(day);
    d.setHours(Math.floor(h), (h % 1) * 60, 0, 0);
    slots.push(d);
  }
  return slots;
}

export function formatSlot(d: Date): string {
  return d.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
}
