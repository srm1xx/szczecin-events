import { useState } from "react";

import type { EventSummary } from "../api/client";
import { monogram } from "../lib/format";

/** The event's own picture when the source has one; otherwise the venue's monogram on the pale tint. */
export function Thumb({ event, size }: { event: EventSummary; size: number }) {
  const [failed, setFailed] = useState(false);
  const label = event.venue?.name ?? event.location_raw ?? event.title;

  if (event.image_url && !failed) {
    return (
      <img
        className="thumb"
        src={event.image_url}
        alt=""
        width={size}
        height={size}
        loading="lazy"
        referrerPolicy="no-referrer"
        onError={() => setFailed(true)}
      />
    );
  }
  return (
    <span className="thumb thumb-mono" style={{ width: size, height: size }} aria-hidden="true">
      {monogram(label)}
    </span>
  );
}
