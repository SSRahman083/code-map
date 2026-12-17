import { db } from "./db";
import { advance, cancelOrder } from "./orders";

export async function chargeCard(orderId: string, cardToken: string): Promise<boolean> {
  const o = db.orders.get(orderId);
  if (!o) return false;
  const ok = cardToken.startsWith("tok_") && o.totalCents > 0;
  if (ok) advance(orderId);
  else cancelOrder(orderId);
  return ok;
}

export function refund(orderId: string) {
  cancelOrder(orderId);
}
