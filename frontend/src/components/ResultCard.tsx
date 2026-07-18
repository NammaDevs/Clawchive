import type {SearchResult} from '../lib/api';

/** Props for {@link ResultCard}. */
export interface ResultCardProps {
  /** The single search hit to render. */
  readonly result: SearchResult;
  /** Called with this result when the card is activated (click/Enter/Space). */
  readonly onSelect: (result: SearchResult) => void;
}

/** Fallback text shown when a result has neither caption nor transcript. */
const NO_CAPTION = 'No caption available';

/**
 * Picks the best available snippet to show on the card, preferring the caption
 * and falling back to the transcript snippet, then to a placeholder.
 */
function snippetFor(result: SearchResult): string {
  return result.caption ?? result.transcript_snippet ?? NO_CAPTION;
}

/**
 * The media-type indicator. The `/search` response carries no thumbnail URL
 * (only `source_url` back to the platform), so images and audio get a glyph
 * placeholder and video gets a play icon; a real inline preview is deferred to
 * the MediaDetail view (Prompt 12), which has `local_path` to work with.
 */
function MediaPreview({
  mediaType,
}: {
  readonly mediaType: SearchResult['media_type'];
}) {
  const glyph = mediaType === 'video' ? '▶' : mediaType === 'audio' ? '♪' : '🖼';
  return (
    <div
      className={`result-card__preview result-card__preview--${mediaType}`}
      aria-hidden="true"
    >
      <span className="result-card__glyph">{glyph}</span>
    </div>
  );
}

/**
 * A single search result rendered as a clickable card: a media-type preview,
 * the caption (or transcript) snippet, and a source-platform badge. Activating
 * the card opens the detail view via {@link ResultCardProps.onSelect}.
 */
export function ResultCard({result, onSelect}: ResultCardProps) {
  return (
    <button
      type="button"
      className="result-card"
      onClick={() => onSelect(result)}
    >
      <MediaPreview mediaType={result.media_type} />
      <div className="result-card__body">
        <p className="result-card__snippet">{snippetFor(result)}</p>
        <div className="result-card__meta">
          <span className="result-card__badge">{result.source_platform}</span>
        </div>
      </div>
    </button>
  );
}
