import {useEffect} from 'react';
import type {SearchResult} from '../lib/api';

/** Props for {@link MediaDetail}. */
export interface MediaDetailProps {
  /** The result whose details to show. */
  readonly result: SearchResult;
  /** Called when the user dismisses the modal (overlay, close button, Escape). */
  readonly onClose: () => void;
}

/**
 * Inline preview for the detail view.
 *
 * The `/search` response carries no `local_path` and no direct media URL — only
 * `source_url`, which points at the originating platform *post*, not a raw
 * file. The static file route that would serve `local_path` (native <img> /
 * <video>) is not wired up yet, so for now we link out to the source rather
 * than embedding. Swap this for real <img>/<video> once that route exists.
 */
function InlinePreview({result}: {readonly result: SearchResult}) {
  return (
    <div className="media-detail__preview">
      <span className="media-detail__preview-note">
        Inline {result.media_type} preview isn’t wired up yet — open the
        original instead.
      </span>
      <a
        className="media-detail__preview-link"
        href={result.source_url}
        target="_blank"
        rel="noopener noreferrer"
      >
        Open original {result.media_type}
      </a>
    </div>
  );
}

/**
 * Modal detail view for a single search result. Shows the full caption, the
 * transcript snippet if present, the source platform with a link back to the
 * original post, and an inline preview placeholder (see {@link InlinePreview}).
 *
 * Closes on Escape, on overlay click, and via the close button. Uses dialog
 * a11y roles; body scroll is locked while open.
 */
export function MediaDetail({result, onClose}: MediaDetailProps) {
  useEffect(() => {
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        onClose();
      }
    };
    document.addEventListener('keydown', handleKeyDown);
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    return () => {
      document.removeEventListener('keydown', handleKeyDown);
      document.body.style.overflow = previousOverflow;
    };
  }, [onClose]);

  return (
    <div className="media-detail__overlay" onClick={onClose}>
      <div
        className="media-detail"
        role="dialog"
        aria-modal="true"
        aria-labelledby="media-detail-title"
        onClick={event => event.stopPropagation()}
      >
        <header className="media-detail__header">
          <span className="media-detail__badge">{result.source_platform}</span>
          <button
            className="media-detail__close"
            type="button"
            aria-label="Close"
            onClick={onClose}
          >
            ×
          </button>
        </header>

        <InlinePreview result={result} />

        <h2 id="media-detail-title" className="media-detail__section-title">
          Caption
        </h2>
        <p className="media-detail__caption">
          {result.caption ?? 'No caption available.'}
        </p>

        {result.transcript_snippet !== null && (
          <>
            <h3 className="media-detail__section-title">Transcript</h3>
            <p className="media-detail__transcript">
              {result.transcript_snippet}
            </p>
          </>
        )}

        <footer className="media-detail__footer">
          <span className="media-detail__source-label">
            Source: {result.source_platform}
          </span>
          <a
            className="media-detail__source-link"
            href={result.source_url}
            target="_blank"
            rel="noopener noreferrer"
          >
            View original post
          </a>
        </footer>
      </div>
    </div>
  );
}
