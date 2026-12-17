import { restockMorning } from "../../server/stock";

export default function KitchenMorningPage() {
  return <form action={async (f: FormData) => { "use server"; restockMorning(Object.fromEntries([...f].map(([k, v]) => [k, Number(v)]))); }} />;
}
