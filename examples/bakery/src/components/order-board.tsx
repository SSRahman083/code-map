import { formatSlot } from "../lib/dates";
import { formatPrice } from "../lib/money";
import { Button } from "./button";

export function OrderBoard({ orders, onAdvance }: { orders: { id: string; pickupAt: string; totalCents: number; status: string }[]; onAdvance: (id: string) => void }) {
  return (
    <table>
      <tbody>
        {orders.map((o) => (
          <tr key={o.id}>
            <td>{formatSlot(new Date(o.pickupAt))}</td>
            <td>{formatPrice(o.totalCents)}</td>
            <td>{o.status}</td>
            <td><Button onClick={() => onAdvance(o.id)}>Next step</Button></td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
