import {useState} from 'react';
import {SearchBar} from './components/SearchBar';
import {ResultsGrid} from './components/ResultsGrid';
import {MediaDetail} from './components/MediaDetail';
import {ApiError, searchMedia} from './lib/api';
import type {SearchResult} from './lib/api';

/**
 * Where the search flow currently is. `idle` is the initial state before any
 * search has run; the rest map to the loading, failed, and settled outcomes of
 * a request.
 */
type SearchStatus = 'idle' | 'loading' | 'error' | 'done';

/** Number of skeleton placeholder cards to show while a search is loading. */
const SKELETON_COUNT = 6;

/** Loading placeholder: a grid of shimmering skeleton cards. */
function LoadingSkeleton() {
  return (
    <ul className="results-grid" aria-hidden="true">
      {Array.from({length: SKELETON_COUNT}, (_unused, index) => (
        <li key={index} className="results-grid__item">
          <div className="skeleton-card" />
        </li>
      ))}
    </ul>
  );
}

/** The Clawchive search page: search bar plus its loading/empty/error/results. */
export default function App() {
  const [status, setStatus] = useState<SearchStatus>('idle');
  const [results, setResults] = useState<readonly SearchResult[]>([]);
  const [errorMessage, setErrorMessage] = useState('');
  const [selected, setSelected] = useState<SearchResult | null>(null);

  const handleSearch = async (query: string) => {
    setStatus('loading');
    setErrorMessage('');
    setSelected(null);
    try {
      const hits = await searchMedia(query);
      setResults(hits);
      setStatus('done');
    } catch (error) {
      const message =
        error instanceof ApiError
          ? error.message
          : 'Something went wrong while searching.';
      setErrorMessage(message);
      setStatus('error');
    }
  };

  return (
    <main className="app">
      <header className="app__header">
        <h1 className="app__title">Clawchive</h1>
        <p className="app__tagline">Search your archived media.</p>
      </header>

      <SearchBar isLoading={status === 'loading'} onSearch={handleSearch} />

      <section className="app__results">
        {status === 'loading' && <LoadingSkeleton />}

        {status === 'error' && (
          <p className="app__state app__state--error" role="alert">
            {errorMessage}
          </p>
        )}

        {status === 'done' && results.length === 0 && (
          <p className="app__state app__state--empty">
            No matches — try a different phrase.
          </p>
        )}

        {status === 'done' && results.length > 0 && (
          <ResultsGrid results={results} onSelect={setSelected} />
        )}
      </section>

      {selected !== null && (
        <MediaDetail result={selected} onClose={() => setSelected(null)} />
      )}
    </main>
  );
}
