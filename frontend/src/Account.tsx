import { useEffect, useState } from 'react';

type Pais={id:number;nome:string;codigo:string};
type User={nome_completo:string;email:string;perfil:string};
type Mode='login'|'cadastro'|'recuperacao'|'redefinir'|'conta';
const resetToken=new URLSearchParams(window.location.search).get('recuperacao');
export const hasResetToken=Boolean(resetToken);
if(resetToken) history.replaceState(null,'',window.location.pathname);
async function request(path:string, body?:object, token?:string) {
 const response=await fetch('/api/'+path,{method:body?'POST':'GET',headers:{...(body?{'Content-Type':'application/json'}:{}),...(token?{Authorization:'Bearer '+token}:{})},body:body?JSON.stringify(body):undefined});
 if(response.status===204)return {};
 const data=await response.json();
 if(!response.ok) throw new Error(typeof data.detail==='string'?data.detail:'Confira os dados informados.');
 return data;
}
export function Account({paises, onClose}:{paises:Pais[];onClose:()=>void}) {
 const [mode,setMode]=useState<Mode>(resetToken?'redefinir':sessionStorage.getItem('sessao')?'conta':'login');
 const [email,setEmail]=useState(''),[senha,setSenha]=useState(''),[nome,setNome]=useState(''),[data,setData]=useState(''),[pais,setPais]=useState('');
 const [message,setMessage]=useState(''),[error,setError]=useState(''),[busy,setBusy]=useState(false),[user,setUser]=useState<User|null>(null);
 useEffect(()=>{if(mode==='conta'){const token=sessionStorage.getItem('sessao');if(token)request('conta',undefined,token).then(setUser).catch(()=>{sessionStorage.removeItem('sessao');setMode('login');setError('Sessão expirada. Entre novamente.')})}},[mode]);
 function go(m:Mode){setError('');setMessage('');setMode(m)}
 async function submit(e:React.FormEvent){e.preventDefault();setBusy(true);setError('');setMessage('');try{
  if(mode==='login'){const r=await request('login',{email,senha});sessionStorage.setItem('sessao',r.token);setSenha('');go('conta')}
  else if(mode==='cadastro'){const r=await request('cadastro',{email,senha,nome_completo:nome,data_nascimento:data,id_pais:Number(pais)});setSenha('');go('login');setMessage(r.mensagem)}
  else if(mode==='recuperacao'){const r=await request('recuperacao',{email});setMessage(r.mensagem)}
  else if(mode==='redefinir'){const r=await request('redefinir-senha',{token:resetToken,senha});setSenha('');go('login');setMessage(r.mensagem)}
 }catch(err){setError(err instanceof Error?err.message:'Não foi possível concluir a operação.')}finally{setBusy(false)}}
 async function logout(){setBusy(true);try{await request('logout',{},sessionStorage.getItem('sessao')||undefined);sessionStorage.removeItem('sessao');setUser(null);go('login')}catch{setError('Não foi possível encerrar a sessão. Tente novamente.')}finally{setBusy(false)}}
 return <section className="account"><button className="back" onClick={onClose}>← Voltar ao catálogo</button><p className="eyebrow">SUA CONTA</p><h1>{mode==='conta'?'Olá, '+(user?.nome_completo||'') : mode==='cadastro'?'Crie sua conta':mode==='recuperacao'?'Recuperar acesso':mode==='redefinir'?'Defina uma nova senha':'Boas-vindas de volta'}</h1>{mode==='conta'?<><p>{user?.email}</p><button disabled={busy} onClick={logout}>Sair da conta</button></>:<form onSubmit={submit} className="account-form">{mode==='cadastro'&&<><label>Nome completo<input required minLength={2} maxLength={150} value={nome} onChange={e=>setNome(e.target.value)}/></label><label>Data de nascimento<input required type="date" value={data} onChange={e=>setData(e.target.value)}/></label><label>País<select required value={pais} onChange={e=>setPais(e.target.value)}><option value="">Selecione um país</option>{paises.map(r=><option key={r.id} value={r.id}>{r.nome}</option>)}</select></label></>}{mode!=='redefinir'&&<label>Email<input required type="email" maxLength={254} autoComplete="email" value={email} onChange={e=>setEmail(e.target.value)}/></label>}{mode!=='recuperacao'&&<label>Senha<input required type="password" minLength={10} maxLength={128} autoComplete={mode==='login'?'current-password':'new-password'} value={senha} onChange={e=>setSenha(e.target.value)}/><small>Mínimo de 10 caracteres.</small></label>}<button type="submit" disabled={busy}>{busy?'Aguarde...':mode==='login'?'Entrar':mode==='cadastro'?'Criar conta':mode==='recuperacao'?'Enviar instruções':'Alterar senha'}</button></form>}{error&&<p role="alert">{error}</p>}{message&&<p role="status">{message}</p>}<div className="account-links">{mode==='login'&&<><button onClick={()=>go('cadastro')}>Criar conta</button><button onClick={()=>go('recuperacao')}>Esqueci minha senha</button></>}{mode!=='login'&&mode!=='conta'&&<button onClick={()=>go('login')}>Voltar para entrar</button>}</div></section>
}
