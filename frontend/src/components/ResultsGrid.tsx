import type {SearchResult} from '../lib/api';
import {ResultCard} from './ResultCard';

/** Props for {@link ResultsGrid}. */
export interface ResultsGridProps {
  /** The results to render, one card each. */
  readonly results: readonly SearchResult[];
  /** Called with a result when its card is selected, to open the detail view. */
  readonly onSelect: (result: SearchResult) => void;
}

/**
 * Renders the search results as a responsive grid of {@link ResultCard}s.
 * Empty/loading/error states are handled by the parent, so this component
 * assumes it is given a non-empty list.
 */
export function ResultsGrid({results, onSelect}: ResultsGridProps) {
  return (
    <ul className="results-grid" aria-label="Search results">
      {results.map(result => (
        <li key={result.media_id} className="results-grid__item">
          <ResultCard result={result} onSelect={onSelect} />
        </li>
      ))}
    </ul>
  );
}
