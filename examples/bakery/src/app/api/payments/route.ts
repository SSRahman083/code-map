import { chargeCard } from "../../../server/payments";

export async function POST(req: Request) {
  const { orderId, cardToken } = await req.json();
  return Response.json({ paid: await chargeCard(orderId, cardToken) });
}
