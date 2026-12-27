/** An open, empty box with a few sparks: the illustration of the empty lists. */
export function EmptyBox() {
  return (
    <svg aria-hidden viewBox="0 0 120 90" className="h-20 w-28" fill="none" strokeWidth="3" strokeLinejoin="round" strokeLinecap="round">
      <ellipse cx="60" cy="82" rx="44" ry="5" className="fill-surface-2" />
      <path d="M26 40v32l34 10 34-10V40L60 50z" className="fill-surface stroke-control" />
      <path d="M26 40l34-10 34 10-34 10zM60 50v32" className="stroke-control" />
      <path d="M26 40L12 30l33-10 15 10M94 40l14-10-33-10-15 10" className="stroke-primary" />
      <path d="M60 6v9M40 9l5 7M80 9l-5 7" className="stroke-primary" />
    </svg>
  );
}
