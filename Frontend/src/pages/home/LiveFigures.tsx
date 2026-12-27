/**
 * PLACEHOLDER, waiting for the team's answer: live public figures (items redistributed and offers
 * received this year) would need a new public endpoint returning those two counts and nothing
 * personal. It is not built, so there is no data and the section shows nothing.
 */
export function LiveFigures({ figures }: { figures?: { redistributed: number; offers: number } }) {
  if (!figures) return null;
  return (
    <section aria-labelledby="figures" className="flex flex-col gap-3">
      <h2 id="figures">This year</h2>
      <p>
        {figures.offers} offers received, {figures.redistributed} items redistributed.
      </p>
    </section>
  );
}
