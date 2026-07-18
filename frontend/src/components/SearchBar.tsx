import {useState} from 'react';
import type {FormEvent} from 'react';

/** Props for {@link SearchBar}. */
export interface SearchBarProps {
  /** Whether a search request is currently in flight. Disables the controls. */
  readonly isLoading: boolean;
  /** Called with the trimmed query when the user submits a non-empty search. */
  readonly onSearch: (query: string) => void;
}

/**
 * Controlled search input with a submit button. Both the input and the button
 * are disabled while a request is in flight, and empty/whitespace queries are
 * ignored so we never fire a pointless search.
 */
export function SearchBar({isLoading, onSearch}: SearchBarProps) {
  const [value, setValue] = useState('');

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const query = value.trim();
    if (query.length === 0 || isLoading) {
      return;
    }
    onSearch(query);
  };

  return (
    <form className="search-bar" onSubmit={handleSubmit} role="search">
      <input
        className="search-bar__input"
        type="search"
        name="query"
        placeholder="Search your archived media…"
        aria-label="Search query"
        value={value}
        disabled={isLoading}
        onChange={event => setValue(event.target.value)}
      />
      <button
        className="search-bar__submit"
        type="submit"
        disabled={isLoading || value.trim().length === 0}
      >
        {isLoading ? 'Searching…' : 'Search'}
      </button>
    </form>
  );
}
