import { db } from "./db";

/** Takes items out of stock when an order is placed. Fails if any item ran out. */
export function reserve(items: { itemId: string; qty: number }[]): boolean {
  for (const i of items) if ((db.stock.get(i.itemId) ?? 0) < i.qty) return false;
  for (const i of items) db.stock.set(i.itemId, (db.stock.get(i.itemId) ?? 0) - i.qty);
  return true;
}

export function release(items: { itemId: string; qty: number }[]) {
  for (const i of items) db.stock.set(i.itemId, (db.stock.get(i.itemId) ?? 0) + i.qty);
}

export function restockMorning(counts: Record<string, number>) {
  for (const [id, n] of Object.entries(counts)) db.stock.set(id, n);
}
