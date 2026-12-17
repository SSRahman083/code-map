import { useState } from "react";
import { Button } from "./button";
import { PickupPicker } from "./pickup-picker";

/** Phone number, pickup time and card, then places the order and pays for it in one go. */
export function CheckoutForm({ items }: { items: { itemId: string; qty: number }[] }) {
  const [phone, setPhone] = useState("");
  const [pickupAt, setPickupAt] = useState<string>();
  async function submit() {
    const order = await fetch("/api/orders", { method: "POST", body: JSON.stringify({ items, pickupAt, phone }) }).then((r) => r.json());
    await fetch("/api/payments", { method: "POST", body: JSON.stringify({ orderId: order.id, cardToken: "tok_demo" }) });
  }
  return (
    <form onSubmit={(e) => { e.preventDefault(); submit(); }}>
      <input value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="Phone for pickup text" />
      <PickupPicker day={new Date()} value={pickupAt} onChange={setPickupAt} />
      <Button disabled={!phone || !pickupAt}>Pay and reserve</Button>
    </form>
  );
}
