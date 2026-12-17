/** A tiny in-memory store standing in for a real database in this demo. */
export const db = {
  orders: new Map<string, Order>(),
  stock: new Map<string, number>(),
};

export interface Order {
  id: string;
  items: { itemId: string; qty: number }[];
  totalCents: number;
  pickupAt: string;
  status: "new" | "paid" | "baking" | "ready" | "collected";
  phone: string;
}

export function newId(): string {
  return Math.random().toString(36).slice(2, 10);
}
