import { db } from "./db";

export interface MenuItem { id: string; name: string; priceCents: number; bakedDaily: boolean }

const MENU: MenuItem[] = [
  { id: "sour", name: "Sourdough loaf", priceCents: 650, bakedDaily: true },
  { id: "crois", name: "Butter croissant", priceCents: 325, bakedDaily: true },
  { id: "cinn", name: "Cinnamon bun", priceCents: 375, bakedDaily: true },
  { id: "cake", name: "Lemon cake (whole)", priceCents: 2800, bakedDaily: false },
];

/** Everything on today's menu, with how many are left. */
export function todaysMenu(): (MenuItem & { left: number })[] {
  return MENU.map((m) => ({ ...m, left: db.stock.get(m.id) ?? 0 }));
}

export function findItem(id: string): MenuItem | undefined {
  return MENU.find((m) => m.id === id);
}
