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
const bot=require('./bot'),db=bot.__load('store'),docs=bot.__load('documentos'),eco=bot.__load('economia'),cfg=bot.__load('config'),pol=bot.__load('police');
const A='111111111111111111',B='222222222222222222',ADMIN='333333333333333333',A2=bot.p38Key(A,2);const adminRole=Object.keys(cfg.ADMIN_ROLE_LEVELS)[0],pf=cfg.POLICIAL_ROLE_IDS.PF;
let data=db.normalize({rgs:{[A]:{nome:'A1',numero:'11.111.111-1',status:'aprovado'},[A2]:{nome:'A2',numero:'22.222.222-2',status:'aprovado'},[B]:{nome:'B',numero:'33.333.333-3',status:'aprovado'}},economia:{contas:{},empresas:{},movimentos:[],pendencias:{}}});
const ac=(uid,n,pix)=>({uid,nome:data.rgs[uid].nome,numero:n,pix,saldo:200000,reservado:0,bloqueado:0,rg:data.rgs[uid].numero});
data.economia.contas[A]=ac(A,'ACC1','GRP-1');data.economia.contas[A2]=ac(A2,'ACC2','GRP-2');data.economia.contas[B]=ac(B,'ACC3','GRP-3');data.economia.empresas['EMP-1']={id:'EMP-1',nome:'Cafeteria',setor:'Alimentação',owner:B,pix:'EMPPIX-1',saldo:1000,reservado:0,bloqueado:0};
db.read=()=>structuredClone(data);db.write=d=>{data=structuredClone(d);};db.update=fn=>{const d=structuredClone(data),r=fn(d);data=d;return r;};
const client={user:{id:'999999999999999999'},channels:{cache:new Map(),fetch:async()=>({isTextBased:()=>true,send:async()=>{},permissionsFor:()=>({has:()=>false}),guild:{roles:{everyone:{}}}})},users:{fetch:async()=>({send:async()=>{}})}};
const live={};
function ctx({id=A,roles=[],kind='button',cid='',vals=[],fields={},options={}}={}){const out={id:'test',guild:{id:'1517613922054701208',members:{fetch:async arg=>({id:arg.user,guild:{id:'1517613922054701208'},roles:{cache:new Map((live[arg.user]||[]).map(r=>[r,{}]))}})}},guildId:'1517613922054701208',channelId:'test',client,user:{id},member:{roles},customId:cid,values:vals,fields:{getTextInputValue:k=>fields[k]??''},options:{getSubcommand:()=>options.sub,getUser:()=>options.pessoa,getString:()=>options.tipo||null,getInteger:()=>options.slot},commandName:options.commandName,deferred:false,replied:false,isChatInputCommand:()=>kind==='command',isButton:()=>kind==='button',isUserSelectMenu:()=>kind==='user',isStringSelectMenu:()=>kind==='select',isRoleSelectMenu:()=>false,isModalSubmit:()=>kind==='modal',reply:async p=>{out.payload=p;out.replied=true;},followUp:async p=>{out.payload=p;},showModal:async p=>{out.modal=p.toJSON?p.toJSON():p;out.replied=true;},deferReply:async()=>{out.deferred=true;},editReply:async p=>{out.payload=p;},update:async p=>{out.payload=p;}};return out;}
let n=0;const check=(v,name)=>{assert.ok(v,name);console.log('OK',++n,name);};
const expect=async(fn,re,name)=>{await assert.rejects(fn,re);check(true,name);};
const prep=async(slot,cid,fields)=>{const i=ctx({kind:'modal',cid:`p38b${slot}:ACC${slot}:eco:${cid}`,fields});await bot.p38Dispatch(i,db,null,eco);return Object.values(data.economia.pendencias).at(-1);};
const confirm=async(slot,p)=>bot.p38Dispatch(ctx({cid:`p38b${slot}:ACC${slot}:eco:pixok:${p.id}`}),db,null,eco);
(async()=>{
 const policeRole=cfg.POLICIAL_ROLE_IDS.PF, civil=cfg.POLICIAL_ROLE_IDS.PC, alto='1531391318914240664';
 const run=async(id=A,slot)=>{const i=ctx({id,kind:'command',options:{slot}});let flags; i.deferReply=async p=>{flags=p.flags;i.deferred=true;};i.pages=[];i.editReply=async p=>i.pages.push(p);i.followUp=async p=>i.pages.push(p);await docs.funcional(i);return {i,flags,text:JSON.stringify(i.pages)};};
 live[B]=[policeRole,alto];let r=await run(B);check(r.flags===64&&r.i.pages[0].flags===32768,'Consulta privada em Components V2');check(r.text.includes('Polícia Federal')&&r.text.includes('Alto Comando')&&r.text.includes('🟢 Ativa'),'Emissão automática e classificação');check(!r.text.includes('A1')&&!r.text.includes('22.222.222-2'),'Não exibe dados de terceiros');
 live[A]=[policeRole,civil];r=await run(A);check(r.text.includes('Vínculo pendente')&&r.text.includes('f41:'+A+':self'),'Dois RGs: escolha de vínculo');
 await docs.bindDispatch(ctx({cid:`f41:${A}:rg:${A}:s:PF`,kind:'select',vals:[A2]}));
 r=await run(A,2);check(r.text.includes('Personagem 2')&&r.text.includes('Polícia Federal')&&!r.text.includes('**Nome:** A1'),'Filtro do segundo personagem');
 const doc=Object.values(data.documentos).find(x=>x.uid===A2&&x.v41Instituicao==='PF');data.documentos[doc.id].status='suspenso';r=await run(A,2);check(r.text.includes('🟡 Suspensa'),'Suspensão administrativa preservada');
 live[A]=[civil];r=await run(A,2);check(r.text.includes('🔴 Revogada'),'Perda de cargo invalida funcional');
 live[A]=[policeRole,civil];r=await run(A,2);check(r.text.includes('🟡 Suspensa'),'Retorno ao cargo não remove suspensão');
 r=await run(ADMIN);check(r.text.includes('Nenhum RG aprovado'),'Sem RG não emite documento');
 r=await run(B,2);check(r.text.includes('Personagem 2 não possui RG aprovado'),'Personagem inexistente');
 const foreign=ctx({kind:'command'});foreign.guildId='outro';await expect(()=>docs.funcional(foreign),/exclusivo/,'Bloqueio de servidor externo');
 const src=require('node:fs').readFileSync(require.resolve('./bot'),'utf8');check(src.includes("setName('funcional')")&&src.includes("if (name === 'funcional')"),'Registro e roteamento do comando');
 console.log('Total V45:',n);
})().catch(e=>{console.error(e);process.exitCode=1;});
