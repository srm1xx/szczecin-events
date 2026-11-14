/** Split scraped plain text into readable paragraphs. */
export function Description({ text, lang }: { text: string; lang?: string | null }) {
  const parts = text
    .split(/\n+/)
    .map((part) => part.trim())
    .filter(Boolean);

  if (parts.length === 0) return null;

  return (
    <div className="description" lang={lang ?? undefined}>
      {parts.map((part, index) => (
        <p key={index}>{part}</p>
      ))}
    </div>
  );
}
