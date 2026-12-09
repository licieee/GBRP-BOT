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
 const roles=['1531423803408912405','1531424864072761364','1531426372583559208','1531424418436354048','1531425933729337364','1531426831817900162','1531420294474891264','1531420673233260686','1531421996473385091','1531422462976463078','1531422798147223562','1531421181964451951','1531876225122045962','1531417189729435758','1531421767950930041'];
 live[B]=roles;const i=ctx({id:A,kind:'command',options:{pessoa:{id:B}}});i.pages=[];i.editReply=async p=>i.pages.push(p);i.followUp=async p=>i.pages.push(p);await docs.funcional(i);const t=JSON.stringify(i.pages);check(Object.values(data.documentos).filter(x=>x.uid===B).length===15,'15 novos cargos emitem documentos');check(t.includes('Governador')&&t.includes('Defensor público')&&t.includes('Vice-presidente do Tribunal de Justiça'),'Classificações específicas');check(t.includes(B)&&!t.includes('**Nome:** A1'),'Consulta de terceiro');check(t.includes('Desembargador')&&t.includes('Deputado Estadual'),'Deputado e desembargador emitem documentos');
 live[A]=roles;const j=ctx({id:B,kind:'command',options:{pessoa:{id:A}}});await docs.funcional(j);check(JSON.stringify(j.payload).includes('Vínculo pendente')&&!JSON.stringify(j.payload).includes(':self'),'Terceiro não recebe botão de vínculo');
 live[B]=[];await docs.funcional(i);check(Object.values(data.documentos).filter(x=>x.uid===B).every(x=>docs.state(x)==='revogado'),'Remoção de cargo invalida documentos');
 console.log('Total V46.1:',n);
})().catch(e=>{console.error(e);process.exitCode=1;});
