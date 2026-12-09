'use strict';
const assert=require('node:assert/strict'), Module=require('node:module');
const orig=Module._load;
class Builder {
 constructor(){this.data={};return new Proxy(this,{get:(t,k)=>{if(k in t)return typeof t[k]==='function'?t[k].bind(t):t[k];if(typeof k==='string'&&k.startsWith('set'))return v=>{let key=k.slice(3).replace(/[A-Z]/g,(a,j)=>(j?'_':'')+a.toLowerCase());t.data[key]=v;return t.proxy||Object.assign(t,{proxy:new Proxy(t,{get:(a,b)=>b in a?typeof a[b]==='function'?a[b].bind(a):a[b]:typeof b==='string'&&b.startsWith('set')?v=>{a.data[b.slice(3).replace(/[A-Z]/g,(x,j)=>(j?'_':'')+x.toLowerCase())]=v;return a.proxy;}:undefined})}).proxy;};}});}
 addComponents(...xs){this.data.components=(this.data.components||[]).concat(xs.flat());return this.proxy||this;}
 addOptions(...xs){this.data.options=(this.data.options||[]).concat(xs.flat());return this.proxy||this;}
 addFields(...xs){this.data.fields=(this.data.fields||[]).concat(xs.flat());return this.proxy||this;}
 toJSON(){const x={...this.data};if(x.components)x.components=x.components.map(y=>y.toJSON?y.toJSON():y);return x;}
}
const typed=t=>class extends Builder{constructor(){super();this.data.type=t;}};
const discord={EmbedBuilder:typed(0),ActionRowBuilder:typed(1),ButtonBuilder:typed(2),StringSelectMenuBuilder:typed(3),TextInputBuilder:typed(4),UserSelectMenuBuilder:typed(5),ModalBuilder:typed(0),ButtonStyle:{Primary:1,Secondary:2,Success:3,Danger:4},TextInputStyle:{Short:1,Paragraph:2},MessageFlags:{Ephemeral:64,IsComponentsV2:32768},PermissionFlagsBits:{ViewChannel:1},AttachmentBuilder:typed(0)};
Module._load=function(name,...args){if(name==='discord.js')return discord;if(name==='json-bigint')return ()=>JSON;return orig.call(this,name,...args);};
const bot=require('./bot'),db=bot.__load('store'),mod=bot.__load('tickets42');
const G='1517613922054701208', U='111111111111111111', S='222222222222222222', S2='333333333333333333', OTHER='444444444444444444', BOT='555555555555555555', STAFF=mod.staffIds[0], MOD=mod.staffIds[11];
let data=db.normalize({rgs:{[U]:{nome:'Teste',numero:'RG1'}}});data.economia={contas:{[U]:{saldo:200000}}};
db.read=()=>structuredClone(data);db.update=fn=>{const d=structuredClone(data),r=fn(d);data=d;return r;};
const chans=new Map();let serial=700000000000000000n;const next=()=>String(++serial);let failLog=false;
const g={id:G,client:{user:{id:BOT}},roles:{everyone:{id:G},cache:new Map(mod.staffIds.map(x=>[x,{}]))},members:{fetch:async id=>({id,user:{id,bot:false},roles:{cache:new Map((id===S?[STAFF]:id===S2?[MOD]:[]).map(x=>[x,{}]))}})},channels:{fetch:async id=>{if(!chans.has(id))throw Error('missing channel');return chans.get(id);},create:async opts=>{const ch=make(next(),0);ch.options=opts;ch.overwrites=opts.permissionOverwrites;return ch;}}};
function make(id,type=0){const messages=new Map();const ch={id,type,guildId:G,isTextBased:()=>type===0,permissionsFor:()=>({has:()=>false}),messages:{fetch:async arg=>{if(typeof arg==='string'){if(!messages.has(arg))throw Object.assign(Error('missing'),{code:10008});return messages.get(arg);}return new Map([...messages].reverse().filter(([k])=>!arg.before||BigInt(k)<BigInt(arg.before)).slice(0,arg.limit));}},permissionOverwrites:{set:async p=>{ch.overwrites=p;}},setName:async n=>{ch.name=n;},delete:async()=>{chans.delete(id);},send:async p=>{if(id===mod.C.logs&&failLog)throw Error('Simulated log outage');const m={id:next(),payload:p,author:{id:BOT,tag:'BOT'},createdTimestamp:Date.now(),content:p.content||'',components:p.components||[],attachments:new Map(),embeds:[],edit:async q=>{m.payload=q;m.components=q.components||[];return m;}};messages.set(m.id,m);return m;},raw:messages};chans.set(id,ch);return ch;}
const support=make(mod.C.support),rating=make(mod.C.ratings),logs=make(mod.C.logs);make(mod.C.category,4);
function ctx(action,id=U,ch=mod.C.support,vals=[],fields={},roles=id===S?[STAFF]:id===S2?[MOD]:[]){const i={customId:'t42:'+action,user:{id},member:{roles},guild:g,guildId:G,channelId:ch,values:vals,fields:{getTextInputValue:k=>fields[k]||''},deferred:false,reply:async p=>{i.payload=p;},update:async p=>{i.payload=p;},showModal:async p=>{i.modal=p;},deferReply:async()=>{i.deferred=true;},editReply:async p=>{i.payload=p;}};return i;}
const call=async(...args)=>{const i=ctx(...args);await mod.dispatch(i);return i;};const t=id=>data.ticketsV42.items[String(id)];let count=0;const check=(v,n)=>{assert.ok(v,n);console.log('OK',++count,n);};const reject=async(fn,re,n)=>{await assert.rejects(fn,re);check(true,n);};
(async()=>{
 const pub=mod.publicPanel();check(pub.flags===32768&&Object.keys(mod.cats).length===4&&!JSON.stringify(pub).includes('contra Staff'),'Painel público Components V2 quatro categorias');
 await reject(()=>mod.command(ctx('admin')),/Staff/,'Cidadão não acessa painel administrativo');
 await call('publish',S2);check(support.raw.size===1,'Moderador publica painel');
 await call('publish',S);await call('publish',S);check(support.raw.size===1,'Publicação idempotente');
 const conf=await call('category',U,mod.C.support,['denuncia']);check(conf.payload.flags===32832&&JSON.stringify(conf.payload).includes('Abrir ticket'),'Confirmação privada');
 const can=await call('cancel:'+U);check(can.payload.flags===32768&&Object.keys(data.ticketsV42.items).length===0,'Cancelar não cria canal');
 await reject(()=>call('open:denuncia:'+U,OTHER),/inválida/,'Outro usuário não pode confirmar');
 const open=await call('open:denuncia:'+U);check(open.modal.custom_id==='t42:new:denuncia:'+U,'Formulário de motivo');
 await call('new:denuncia:'+U,U,mod.C.support,[],{reason:'Teste <script>alert(1)</script>'});const c=t(1).channel;const ch=chans.get(c);check(t(1).state==='open'&&ch.options.parent===mod.C.category,'Canal criado na categoria correta');
 const notifyIds=['1531410769223221289','1531410607939649568','1531410484652408892'];
 const initial=ch.raw.get(t(1).panel).payload;
 check(initial.allowedMentions.parse.length===0&&JSON.stringify(initial.allowedMentions.roles)===JSON.stringify(notifyIds)&&initial.allowedMentions.users.length===1&&initial.allowedMentions.users[0]===U,'Somente os três cargos autorizados e o solicitante são mencionados na abertura');
 check(notifyIds.every(id=>JSON.stringify(initial.components).includes('<@&'+id+'>')&&ch.overwrites.some(x=>x.id===id&&x.allow.includes('ViewChannel'))),'Três cargos aparecem no painel e podem visualizar o ticket');
 check(mod.staff(ctx('admin',OTHER,mod.C.support,[],{},[notifyIds[2]])),'Cargo Suporte recebe acesso administrativo apenas no módulo de tickets');
 check(ch.overwrites.find(x=>x.id===G).deny.includes('ViewChannel')&&ch.overwrites.find(x=>x.id===U).allow.includes('ViewChannel'),'Canal privado por permissões');
 check(data.economia.contas[U].saldo===200000&&data.rgs[U].numero==='RG1','Dados anteriores preservados');
 await reject(()=>call('new:outros:'+U,U,mod.C.support,[],{reason:'Outro'}),/já possui/,'Bloqueio de duplicados');
 await reject(()=>call('claim:1',U,c),/Staff/,'Cidadão não assume');
 await call('claim:1',S,c);check(t(1).handler===S,'Staff assume');check(!ch.raw.get(t(1).panel).payload.allowedMentions.roles&&ch.raw.get(t(1).panel).payload.allowedMentions.parse.length===0,'Atualização do painel não repete notificações aos cargos');
 await reject(()=>call('claim:1',S2,c),/já assumido/,'Não sobrescreve responsável');
 await call('addpick:1',S,c,[OTHER]);check(t(1).participants.includes(OTHER)&&ch.overwrites.find(x=>x.id===OTHER),'Adição de participante');
 await call('removepick:1',S,c,[OTHER]);check(!t(1).participants.includes(OTHER)&&!ch.overwrites.find(x=>x.id===OTHER),'Remoção de participante');
 await call('transferpick:1',S2,c,[S2]);check(t(1).handler===S2,'Moderador transfere atendimento de outra staff');
 await call('release:1',S,c);check(!t(1).handler,'Qualquer Staff libera atendimento');await call('claim:1',S2,c);
 await call('prioritypick:1',S2,c,['Alta']);check(t(1).priority==='Alta','Prioridade atualizada');
 await call('catpick:1',S2,c,['tecnico']);check(t(1).cat==='tecnico','Categoria atualizada');
 for(let j=0;j<105;j++){const id=next();ch.raw.set(id,{id,author:{id:U,tag:'<user>'},createdTimestamp:Date.now(),content:j===0?'primeira <script>':'mensagem '+j,attachments:new Map(),components:[],embeds:[]});}
 const files=await mod.transcript(ch,t(1));const html=files[0].attachment.toString();check(html.includes('primeira &lt;script&gt;')&&html.includes('mensagem 104')&&!html.includes('primeira <script>'),'Transcrição paginada e HTML escapado');
 check(logs.raw.size===0,'Nenhum log publicado durante atendimento');
 await call('transcript:1',S2,c);check(logs.raw.size===0,'Botão antigo não gera transcrição manual');
 failLog=true;await call('closeform:1',S2,c,[],{reason:'Resolvido',result:'Concluído'});check(t(1).state==='closed'&&!t(1).archived&&t(1).reviewMessage&&rating.raw.size===1,'Encerramento e avaliação independentes dos logs');
 await call('retry:1',S2,c);check(!t(1).archived&&rating.raw.size===1,'Sincronização não envia transcrição');
 check(ch.overwrites.find(x=>x.id===U).deny.includes('SendMessages'),'Encerrado somente leitura para solicitante');
 check(logs.raw.size===0,'Nenhuma transcrição no encerramento');
 const rm=rating.raw.get(t(1).reviewMessage);check(JSON.stringify(rm.payload).includes('FICHA DE AVALIAÇÃO')&&rm.payload.allowedMentions.users.includes(U)&&rm.payload.allowedMentions.users.includes(S2),'Ficha compacta marca solicitante e atendente');
 await reject(()=>call('stars:1',OTHER,mod.C.ratings,['5']),/não pertence/,'Avaliação exclusiva do solicitante');
 const stars=await call('stars:1',U,mod.C.ratings,['5']);check(stars.modal.custom_id==='t42:rating:1:5','Estrelas abrem formulário');
 await reject(()=>call('rating:1:5',U,mod.C.ratings,[],{comment:' '}),/Preencha/,'Justificativa obrigatória');
 await call('rating:1:5',U,mod.C.ratings,[],{comment:'Ótimo @everyone'});check(t(1).rating.stars===5&&JSON.stringify(rm.payload).includes('5/5')&&rm.payload.allowedMentions.users.length===0,'Nota e comentário publicados sem pings indevidos');
 await reject(()=>call('rating:1:5',U,mod.C.ratings,[],{comment:'Outra'}),/indisponível/,'Avaliação não duplicável');
 await call('reopen:1',S,c);check(t(1).state==='open'&&ch.overwrites.find(x=>x.id===U).allow.includes('SendMessages'),'Reabertura restaura acesso');
 await call('closeform:1',S,c,[],{reason:'Finalizado',result:'Resolvido'});check(rating.raw.size===1&&t(1).rating.stars===5,'Reencerramento preserva avaliação única');
 await reject(()=>call('deleteyes:1',S2,c),/Simulated log outage/,'Falha de transcrição impede excluir');check(chans.has(c)&&t(1).state==='closed','Canal preservado após falha');
 failLog=false;await call('deleteyes:1',S2,c);check(!chans.has(c)&&t(1).state==='deleted'&&t(1).archived,'Moderador exclui após envio');check(logs.raw.size===1&&[...logs.raw.values()][0].payload.files[0].name.endsWith('.html'),'Somente transcrição no canal de logs');
 check(JSON.stringify(mod.rank('all',0)).includes('5.0/5'),'Ranking calcula média');
 check(JSON.stringify(mod.adminPanel()).includes('Encerrados'),'Painel administrativo com estatísticas');
 check(t(1).history.length===0,'Não registra novas ações no histórico');
 console.log('Total V43 tickets:',count);
})().catch(e=>{console.error(e);process.exitCode=1;});
