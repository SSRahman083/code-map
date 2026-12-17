import { todaysMenu } from "../server/menu";
import { MenuCard } from "../components/menu-card";

/** The home page: today's bakes, what's left, and an Add button on each. */
export default function MenuPage() {
  return <main>{todaysMenu().map((m) => <MenuCard key={m.id} {...m} onAdd={() => {}} />)}</main>;
}
