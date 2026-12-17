/** Sends a text message. In this demo it only writes to the log. */
export function textCustomer(phone: string, message: string) {
  console.log(`SMS to ${phone}: ${message}`);
}
