/** The one button style used across the shop. */
export function Button(props: { children: React.ReactNode; onClick?: () => void; disabled?: boolean }) {
  return <button className="btn" onClick={props.onClick} disabled={props.disabled}>{props.children}</button>;
}
