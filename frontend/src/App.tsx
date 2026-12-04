import { useEffect, useRef, useState } from 'react';
import { Account } from './Account';
import { type Pais } from './api';
import { Catalog, initialFilters, MovieDetail, useCatalogRequest, type Genero } from './Catalog';
import { useAuthSession } from './useAuthSession';

export function App() {
  const auth = useAuthSession();
  const [resetToken, setResetToken] = useState(() =>
    new URLSearchParams(window.location.search).get('recuperacao'),
  );
  const [accountOpen, setAccountOpen] = useState(() => resetToken !== null);
  const [filters, setFilters] = useState(initialFilters);
  const [selected, setSelected] = useState<number | null>(null);
  const [retry, setRetry] = useState(0);
  const accountButton = useRef<HTMLButtonElement>(null);

  const generos = useCatalogRequest<Genero[]>('generos', retry);
  const paises = useCatalogRequest<Pais[]>('paises', retry);
  const countries = paises.status === 'ready'
    ? { status: paises.status, items: paises.data }
    : { status: paises.status === 'error' ? 'unavailable' as const : 'loading' as const };

  useEffect(() => {
    const url = new URL(window.location.href);
    if (!url.searchParams.has('recuperacao')) return;
    url.searchParams.delete('recuperacao');
    window.history.replaceState(window.history.state, '', url);
  }, []);

  function openAccount() {
    if (accountOpen) return;
    auth.checkAccount();
    setAccountOpen(true);
  }

  function closeAccount() {
    setResetToken(null);
    setAccountOpen(false);
    accountButton.current?.focus();
  }

  function retryRequest() {
    setRetry((attempt) => attempt + 1);
  }

  function closeMovie() {
    setSelected(null);
    window.requestAnimationFrame(() => document.getElementById('catalog-title')?.focus());
  }

  return (
    <>
      <header>
        <a className="brand" href="/" aria-label="Entre Cenas, início"><span>◒</span> ENTRE CENAS</a>
        <button type="button" className="header-account" ref={accountButton} onClick={openAccount}>
          Minha conta <span aria-hidden="true">↗</span>
        </button>
      </header>
      <main>
        {accountOpen ? (
          <Account auth={auth} countries={countries} onRetryCountries={retryRequest}
            resetToken={resetToken} onDiscardReset={() => setResetToken(null)} onClose={closeAccount} />
        ) : selected !== null ? (
          <MovieDetail id={selected} pais={filters.pais} attempt={retry} onRetry={retryRequest} onClose={closeMovie} />
        ) : (
          <Catalog filters={filters} generos={generos.status === 'ready' ? generos.data : []}
            paises={paises.status === 'ready' ? paises.data : []}
            optionsFailed={generos.status === 'error' || paises.status === 'error'}
            attempt={retry} onRetry={retryRequest} onChange={setFilters} onSelect={setSelected} />
        )}
      </main>
      <footer><span>◒ &nbsp; ENTRE CENAS</span></footer>
    </>
  );
}
