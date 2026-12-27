/** The contact details of config/site.ts: the lines that are set, nothing at all otherwise. */
export function Contact({ contact }: { contact: { address: string; phone: string; email: string } }) {
  const lines = [contact.address, contact.phone, contact.email].filter((line) => line.trim());
  if (lines.length === 0) return null;
  return (
    <section aria-labelledby="contact" className="flex flex-col gap-3">
      <h2 id="contact">Contact</h2>
      <address className="not-italic">
        {lines.map((line) => (
          <p key={line}>{line}</p>
        ))}
      </address>
    </section>
  );
}
