import { db, newId, Order } from "./db";
import { findItem } from "./menu";
import { reserve, release } from "./stock";
import { sum } from "../lib/money";
import { textCustomer } from "./notifications";

/**
 * Places a pre-order: checks the items exist, holds them in stock and saves the order.
 * The order stays "new" until payment goes through.
 */
export function placeOrder(items: { itemId: string; qty: number }[], pickupAt: string, phone: string): Order {
  const prices = items.map((i) => (findItem(i.itemId)?.priceCents ?? 0) * i.qty);
  if (!reserve(items)) throw new Error("sold-out");
  const order: Order = { id: newId(), items, totalCents: sum(prices), pickupAt, status: "new", phone };
  db.orders.set(order.id, order);
  return order;
}

export function cancelOrder(id: string) {
  const o = db.orders.get(id);
  if (!o) return;
  release(o.items);
  db.orders.delete(id);
}

/** Moves an order to its next step and texts the customer when it is ready. */
export function advance(id: string) {
  const o = db.orders.get(id);
  if (!o) return;
  const next = { new: "paid", paid: "baking", baking: "ready", ready: "collected", collected: "collected" } as const;
  o.status = next[o.status];
  if (o.status === "ready") textCustomer(o.phone, "Your order is ready for pickup!");
}

export function ordersForDay(day: string): Order[] {
  return [...db.orders.values()].filter((o) => o.pickupAt.startsWith(day));
}
