import { placeOrder, advance } from "../../../server/orders";

/** Called by the checkout page to place a new pre-order. */
export async function POST(req: Request) {
  const { items, pickupAt, phone } = await req.json();
  try {
    return Response.json(placeOrder(items, pickupAt, phone));
  } catch {
    return Response.json({ error: "sold-out" }, { status: 409 });
  }
}

export async function PATCH(req: Request) {
  const { id } = await req.json();
  advance(id);
  return Response.json({ ok: true });
}
