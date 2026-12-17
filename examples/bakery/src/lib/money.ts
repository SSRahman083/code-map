/** Money is kept in cents everywhere, so prices never pick up rounding errors. */
export type Cents = number;

/** Turns cents into a price people read, like "$4.50". */
export function formatPrice(cents: Cents): string {
  return "$" + (cents / 100).toFixed(2);
}

/** Adds up a list of amounts. */
export function sum(amounts: Cents[]): Cents {
  return amounts.reduce((a, b) => a + b, 0);
}

export function applyDiscount(cents: Cents, percent: number): Cents {
  return Math.round(cents * (1 - percent / 100));
}
