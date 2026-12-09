// Amounts, dates and counts: isolated left-to-right so RTL does not reorder them.
const NUMERIC = /((?:PKR )?\d(?:[\d,./-]*\d)?%?)/;

export function UrduPanel({ paragraphs }: { paragraphs: string[] }) {
  return (
    <section className="rounded-xl border border-stone-200 bg-white p-4">
      <h2 className="font-semibold">Explanation in Urdu</h2>
      <div dir="rtl" lang="ur" className="urdu mt-2 space-y-2">
        {paragraphs.map((paragraph) => (
          <p key={paragraph}>
            {paragraph.split(NUMERIC).map((part, index) =>
              index % 2 ? (
                <bdi key={index} dir="ltr" className="whitespace-nowrap">
                  {part}
                </bdi>
              ) : (
                part
              ),
            )}
          </p>
        ))}
      </div>
    </section>
  );
}
