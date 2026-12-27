/** The large check mark or cross, drawn stroke by stroke, that says an answer is recorded. */
export function ResultMark({ refused }: { refused: boolean }) {
  return (
    <svg role="img" aria-label={refused ? "Refused" : "Confirmed"} viewBox="0 0 100 100" className={`result-mark mx-auto size-40 ${refused ? "text-danger" : "text-success"}`} fill="none" stroke="currentColor" strokeWidth="7" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="50" cy="50" r="44" pathLength="1" />
      <path d={refused ? "M34 34l32 32M66 34L34 66" : "M29 52l14 14 29-31"} pathLength="1" />
    </svg>
  );
}
