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
 const now=Date.now(),e=data.economia;
 e.contas[A].saldo=100000;e.contas[A].reservado=10000;e.contas[A].bloqueado=5000;e.contas[A2].saldo=80000;e.contas[B].saldo=200000;e.contas[B].judicialBlock={active:true};
 e.empresas['EMP-1'].saldo=999999999;e.ativos={T:{ticker:'T',nome:'Teste',preco:10000,ultima:now,holders:{[A2]:20},sistema:80,total:100}};
 e.v35={renda:{p:{uid:A,conta:'ACC1',status:'ativa',valor:50000,em:now,bps:30,dias:7},old:{uid:A,conta:'ANTIGA',status:'ativa',valor:999999,em:now,bps:30,dias:7}},wallets:{[A2]:{BTC:{q:1000000}}},coins:{BTC:{nome:'BTC',preco:50000,anterior:50000,ultima:now,vol:800,historico:[]},SOL:{nome:'SOL',preco:40000,anterior:40000,ultima:now,vol:800,historico:[],suspenso:true}},fee:50,salarios:{ativo:false}};
 const saldo=eco.rank43Rows(e,'saldo',now);check(saldo[0].key===A&&saldo[0].value===85000n&&saldo[1].key===A2&&saldo[2].value===0n,'Ranking saldo disponível, exclui reservas e bloqueios');
 const pat=eco.rank43Rows(e,'patrimonio',now);check(pat[0].key===A2&&pat[0].value===330000n&&pat.find(x=>x.key===A).value===150000n&&pat.find(x=>x.key===B).value===200000n,'Patrimônio por personagem inclui cripto, ação, aplicação vigente e saldo total; exclui empresa');
 const pi=ctx({cid:'p38b2:ACC2:eco:rank43:patrimonio'});await bot.p38Dispatch(pi,db,null,eco);check(JSON.stringify(pi.payload).includes('Ranking financeiro')&&JSON.stringify(pi.payload).includes('1º lugar')&&pi.payload.flags===32832,'Painel V2 privado exibe posição do personagem 2');
 const back=ctx({cid:'p38b2:ACC2:eco:rank43:saldo'});await bot.p38Dispatch(back,db,null,eco);check(JSON.stringify(back.payload).includes('2º lugar'),'Alternar para ranking de saldo');
 await expect(()=>bot.p38Dispatch(ctx({cid:'p38b2:VELHA:eco:rank43:saldo'}),db,null,eco),/encerrada|substituída/,'Painel antigo não permite consultar');
 // Validate the final scoped Components V2 payload rather than just its text.
 function controls(payload){const ids=[];function walk(x){if(!x||typeof x!=='object')return;if(Array.isArray(x)){x.forEach(walk);return;}if(typeof x.custom_id==='string')ids.push(x.custom_id);if(x.components)walk(x.components);if(x.accessory)walk(x.accessory);}walk(JSON.parse(JSON.stringify(payload)).components);assert.equal(ids.length,new Set(ids).size,'custom_id duplicado no payload final');return ids;}
 for(const [slot,account] of [[1,'ACC1'],[2,'ACC2']])for(const mode of ['saldo','patrimonio']){
  const prefix=`p38b${slot}:${account}:eco:`;const panel=ctx({cid:prefix+'rank43:'+mode});await bot.p38Dispatch(panel,db,null,eco);
  const body=JSON.parse(JSON.stringify(panel.payload)).components[0].components.filter(c=>c.type===10).map(c=>c.content).join('\n');
  assert.ok(body.includes('**A1** • Personagem 1\n👤 <@'+A+'>'));
  assert.ok(body.includes('**A2** • Personagem 2\n👤 <@'+A+'>'));
  assert.ok(body.includes('**B** • Personagem 1\n👤 <@'+B+'>'));
  assert.ok(!body.includes('<@'+A2+'>'));
  assert.deepEqual(panel.payload.allowedMentions,{parse:[]});
  check(true,`Menções corretas dos titulares sem notificação, ${mode}, personagem ${slot}`);
  const ids=controls(panel.payload);assert.deepEqual(ids,[prefix+'rank43:saldo',prefix+'rank43:patrimonio',prefix+'rank43:refresh:'+mode,prefix+'atualizar']);check(true,`IDs únicos no ranking ${mode}, personagem ${slot}`);
  const refresh=ctx({cid:ids[2]});await bot.p38Dispatch(refresh,db,null,eco);assert.deepEqual(controls(refresh.payload),ids);assert.ok(JSON.stringify(refresh.payload).includes(mode==='saldo'?'Saldo disponível':'Patrimônio total'));check(true,`Atualizar preserva modo ${mode} e personagem ${slot}`);
  const switchMode=ctx({cid:ids[mode==='saldo'?1:0]});await bot.p38Dispatch(switchMode,db,null,eco);assert.ok(controls(switchMode.payload).includes(prefix+'rank43:refresh:'+(mode==='saldo'?'patrimonio':'saldo')));check(true,`Alternar modo ${mode}, personagem ${slot}`);
  const back=ctx({cid:ids[3]});await bot.p38Dispatch(back,db,null,eco);assert.ok(controls(back.payload).includes(prefix+'rank43:saldo'));check(true,`Voltar ao banco, personagem ${slot}, modo ${mode}`);
 }

 const byRoll=(r)=>(min,max)=>max===100?r:min;
 for(const [chance,market] of [[55,'BVG'],[57,'Cripto']]){let up=0,down=0,flat=0;for(let r=0;r<100;r++){const v=eco.market43Move(100000,100000,chance,35,0,byRoll(r));if(v>0)up++;else if(v<0)down++;else flat++;}check(up===chance&&down===95-chance&&flat===5,market+' distribuição de sorteio');}
 const a={preco:100000,ultima:now-300000};eco.market43Bvg(a,now,0,byRoll(0));check(a.preco>100000&&a.precoAnterior===100000&&a.ultima===now,'BVG permite alta');const prev=a.preco;eco.market43Bvg(a,now+300000,0,byRoll(60));check(a.preco<prev,'BVG permite queda');
 let seed=123;const rng=(lo,hi)=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return lo+Math.floor(seed/4294967296*(hi-lo));};let prices=[{em:now+300000,preco:a.preco}];for(let j=2;j<2000;j++){const em=now+j*300000;eco.market43Bvg(a,em,999999999,rng);for(const x of prices.filter(x=>em-x.em<=1800000))assert.ok(a.preco/x.preco<=1.05+1e-9&&a.preco/x.preco>=.95-1e-9);prices.push({em,preco:a.preco});}check(true,'1998 janelas BVG respeitam limite móvel de 5%');
 const coin={preco:10000000,vol:800,ultima:now-300000,historico:[{em:now-300000,preco:10000000}]};eco.market43Crypto(coin,now,byRoll(0),'BTC');check(coin.preco>10000000&&coin.preco<10200000&&coin.v43Anchor===57855000&&coin.historico.length===2,'BTC referência histórica sem salto no preço nem perda de histórico');const cprev=coin.preco;eco.market43Crypto(coin,now+300000,byRoll(60),'BTC');check(coin.preco<cprev,'Cripto pode cair mesmo abaixo da referência');
 const quoteClient={...client,channels:{cache:new Map(),fetch:async()=>({isTextBased:()=>true,send:async()=>({id:'quote'}),messages:{fetch:async()=>({edit:async()=>{}})}})}};
 db.update(d=>{d.economia.ativos.T.ultima=Date.now()-301000;d.economia.v35.coins.BTC.ultima=Date.now()-301000;d.economia.v35.coins.SOL.ultima=Date.now()-301000;});
 const bvgBefore=data.economia.ativos.T.ultima,cryptoBefore=data.economia.v35.coins.BTC.ultima,suspended=data.economia.v35.coins.SOL.ultima;
 await eco.tick(quoteClient);await eco.investmentsTick(quoteClient);check(data.economia.ativos.T.ultima>bvgBefore&&data.economia.v35.coins.BTC.ultima>cryptoBefore,'Agendadores atualizam ambos após cinco minutos');check(data.economia.v35.coins.SOL.ultima===suspended,'Suspensão preservada');const lastB=data.economia.ativos.T.ultima,lastC=data.economia.v35.coins.BTC.ultima;await eco.tick(quoteClient);await eco.investmentsTick(quoteClient);check(data.economia.ativos.T.ultima===lastB&&data.economia.v35.coins.BTC.ultima===lastC,'Não atualiza antes dos cinco minutos');
 console.log('Total V43 mercado:',n);
})().catch(e=>{console.error(e);process.exitCode=1;});
