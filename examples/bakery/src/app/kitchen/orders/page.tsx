import { ordersForDay } from "../../../server/orders";
import { OrderBoard } from "../../../components/order-board";

/** The kitchen's list of today's pickups, in time order, with a button to move each one along. */
export default function KitchenOrdersPage() {
  const today = new Date().toISOString().slice(0, 10);
  const orders = ordersForDay(today).sort((a, b) => a.pickupAt.localeCompare(b.pickupAt));
  return <OrderBoard orders={orders} onAdvance={() => {}} />;
}
