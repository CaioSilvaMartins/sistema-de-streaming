import { useEffect, useRef, useState } from 'react';
import { Account } from './Account';
import { getJson, type Pais } from './api';
import { useAuthSession } from './useAuthSession';

type Filme = {id:number; titulo:string; ano_lancamento:number; duracao:number; classificacao_indicativa:number; sinopse:string; idioma_original?:string; produtora?:string; generos?:{id:number;tipo:string}[]};
type Genero = {id:number;tipo:string};
type Resultado = {itens:Filme[];total:number;pagina:number;por_pagina:number};
async function get<T>(url: string, signal: AbortSignal): Promise<T> {
  try {
    return await getJson<T>(url, { signal });
  } catch (error) {
    if (signal.aborted) throw error;
    throw new Error('Não foi possível carregar os dados.');
  }
}

export function App(){
 const auth = useAuthSession();
 const [resetToken, setResetToken] = useState(() =>
   new URLSearchParams(window.location.search).get('recuperacao'),
 );
 const [accountOpen, setAccountOpen] = useState(() => resetToken !== null);
 const accountButton = useRef<HTMLButtonElement>(null);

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

 const [busca,setBusca]=useState(''), [genero,setGenero]=useState(''), [pais,setPais]=useState(''), [pagina,setPagina]=useState(1);
 const [generos,setGeneros]=useState<Genero[]>([]), [paises,setPaises]=useState<Pais[]>([]), [resultado,setResultado]=useState<Resultado|null>(null);
 const [selected,setSelected]=useState<number|null>(null), [detalhe,setDetalhe]=useState<Filme|null>(null), [erro,setErro]=useState(''), [opcoesErro,setOpcoesErro]=useState(false), [loading,setLoading]=useState(true), [retry,setRetry]=useState(0);
 const [countryStatus, setCountryStatus] = useState<'loading' | 'ready' | 'unavailable'>('loading');
 useEffect(() => {
   const controller = new AbortController();
   const { signal } = controller;
   setOpcoesErro(false);
   get<Genero[]>('generos', signal).then(
     (items) => { if (!signal.aborted) setGeneros(items); },
     () => { if (!signal.aborted) setOpcoesErro(true); },
   );
   setCountryStatus('loading');
   get<Pais[]>('paises', signal).then(
     (items) => {
       if (signal.aborted) return;
       setPaises(items);
       setCountryStatus('ready');
     },
     () => {
       if (signal.aborted) return;
       setCountryStatus('unavailable');
       setOpcoesErro(true);
     },
   );
   return () => controller.abort();
 }, [retry]);
 useEffect(()=>{const c=new AbortController();setLoading(true);setErro(''); const p=new URLSearchParams({pagina:String(pagina)});if(busca.trim())p.set('busca',busca.trim());if(genero)p.set('genero',genero);if(pais)p.set('pais',pais);get<Resultado>('filmes?'+p,c.signal).then(setResultado).catch(e=>{if(e.name!=='AbortError')setErro(e.message)}).finally(()=>{if(!c.signal.aborted)setLoading(false)});return()=>c.abort()},[busca,genero,pais,pagina,retry]);
 useEffect(()=>{if(selected===null){setDetalhe(null);return} const c=new AbortController();setDetalhe(null);setErro('');setLoading(true);get<Filme>(`filmes/${selected}`+(pais?'?pais='+pais:''),c.signal).then(setDetalhe).catch(e=>{if(e.name!=='AbortError')setErro(e.message)}).finally(()=>{if(!c.signal.aborted)setLoading(false)});return()=>c.abort()},[selected,pais,retry]);
 function change(fn:(v:string)=>void,v:string){fn(v);setPagina(1)}
 const colors=['#b68a6c','#b5a989','#73958d','#ac7772','#8c94a5','#a4a37f'];
 return <><header><a className="brand" href="/" aria-label="Entre Cenas, início"><span>◒</span> ENTRE CENAS</a><button type="button" className="header-account" ref={accountButton} onClick={openAccount}>Minha conta <span aria-hidden="true">↗</span></button></header><main>
 {accountOpen ? <Account
   auth={auth}
   countries={countryStatus === 'ready' ? { status: countryStatus, items: paises } : { status: countryStatus }}
   onRetryCountries={() => setRetry((attempt) => attempt + 1)}
   resetToken={resetToken}
   onDiscardReset={() => setResetToken(null)}
   onClose={closeAccount}
 /> : selected!==null ? <section className="detail"><button className="back" onClick={()=>{setSelected(null);setErro('')}}>← Voltar ao catálogo</button>{loading?<p role="status">Carregando filme...</p>:erro?<div role="alert">{erro} <button onClick={()=>setRetry(retry+1)}>Tentar novamente</button></div>:detalhe&&<><p className="eyebrow">CONHEÇA O FILME</p><h1>{detalhe.titulo}</h1><p className="meta">{detalhe.ano_lancamento} <span>•</span> {detalhe.duracao} min <span>•</span> {detalhe.classificacao_indicativa} anos</p><p className="synopsis">{detalhe.sinopse}</p><div className="facts"><p><b>Gêneros</b><br/>{detalhe.generos?.map(g=>g.tipo).join(', ') || 'Não informado'}</p><p><b>Idioma original</b><br/>{detalhe.idioma_original}</p><p><b>Produtora</b><br/>{detalhe.produtora}</p></div><p className="notice">Catálogo demonstrativo. A reprodução será adicionada em uma etapa futura.</p></>}</section> : <><section className="hero"><div><p className="eyebrow">HISTÓRIAS PARA DESCOBRIR</p><h1>Uma boa história<br/><em>encontra você.</em></h1><p>Explore nosso catálogo, encontre novas perspectivas e escolha sua próxima história.</p><a className="hero-link" href="#catalogo">Explorar o catálogo <span>↘</span></a></div><div className="hero-art" aria-hidden="true"><span>01 / INFINITAS HISTÓRIAS</span><div className="sun"></div><div className="arc"></div><small>UMA SELEÇÃO<br/>PARA VOCÊ</small></div></section><section className="catalog" id="catalogo"><div className="section-head"><div><p className="eyebrow">ENCONTRE SUA PRÓXIMA HISTÓRIA</p><h2>Explore o catálogo<span>.</span></h2></div><p>Filmes e histórias para todos os momentos.</p></div><div className="filters"><label>Buscar por título<input type="search" value={busca} onChange={e=>change(setBusca,e.target.value)} placeholder="Qual história você procura?" /></label><label>Gênero<select value={genero} onChange={e=>change(setGenero,e.target.value)}><option value="">Todos os gêneros</option>{generos.map(g=><option key={g.id} value={g.id}>{g.tipo}</option>)}</select></label><label>País<select value={pais} onChange={e=>change(setPais,e.target.value)}><option value="">Todos os países</option>{paises.map(r=><option key={r.id} value={r.id}>{r.nome}</option>)}</select></label></div>{opcoesErro&&<p role="alert">Não foi possível carregar os filtros. <button onClick={()=>setRetry(retry+1)}>Tentar novamente</button></p>}{loading?<p role="status" className="state">Carregando catálogo...</p>:erro?<p role="alert" className="state">{erro} <button onClick={()=>setRetry(retry+1)}>Tentar novamente</button></p>:<><p className="count">{resultado?.total ?? 0} RESULTADOS</p>{resultado?.itens.length ? <div className="grid">{resultado.itens.map((f,i)=><button className="card" key={f.id} onClick={()=>setSelected(f.id)}><div className="poster" style={{backgroundColor:colors[(f.id+i)%colors.length]}}><span className="poster-number">ENTRE CENAS / {String(f.id).padStart(3,'0')}</span><div className="poster-shape"></div><span className="poster-title">{f.titulo}</span><span className="poster-arrow">↗</span></div><div className="card-info"><strong>{f.titulo}</strong><span>{f.ano_lancamento} · {f.duracao} min</span></div></button>)}</div>:<p className="state">Nenhum filme encontrado. Experimente outros filtros.</p>}<div className="pagination"><button disabled={pagina===1} onClick={()=>setPagina(pagina-1)}>← Anterior</button><span>Página {pagina} de {Math.max(1,Math.ceil((resultado?.total||0)/12))}</span><button disabled={pagina*12 >= (resultado?.total||0)} onClick={()=>setPagina(pagina+1)}>Próxima →</button></div></>}</section></>}
 </main><footer><span>◒ &nbsp; ENTRE CENAS</span><span>HISTÓRIAS PARA TODOS OS MOMENTOS.</span></footer></>;
}
