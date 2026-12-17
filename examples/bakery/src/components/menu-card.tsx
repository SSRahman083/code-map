import { formatPrice } from "../lib/money";
import { Button } from "./button";

export function MenuCard({ name, priceCents, left, onAdd }: { name: string; priceCents: number; left: number; onAdd: () => void }) {
  return (
    <article className="card">
      <h3>{name}</h3>
      <p>{formatPrice(priceCents)}</p>
      {left > 0 ? <Button onClick={onAdd}>Add</Button> : <p className="muted">Sold out today</p>}
    </article>
  );
}
