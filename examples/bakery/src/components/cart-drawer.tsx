import { formatPrice, sum } from "../lib/money";
import { Button } from "./button";

/** The basket that slides in from the side, with a running total. */
export function CartDrawer({ lines, onCheckout }: { lines: { name: string; cents: number }[]; onCheckout: () => void }) {
  const total = sum(lines.map((l) => l.cents));
  return (
    <aside className="drawer">
      {lines.map((l) => <div key={l.name}>{l.name} · {formatPrice(l.cents)}</div>)}
      <strong>Total {formatPrice(total)}</strong>
      <Button onClick={onCheckout} disabled={!lines.length}>Choose pickup time</Button>
    </aside>
  );
}
