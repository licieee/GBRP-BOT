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
 check(data.documentos&&Object.keys(data.documentos).length===0,'Migração cria documentos sem alterar RGs');
 const menu=ctx({cid:'p38b2:ACC2:eco:pix'});await bot.p38Dispatch(menu,db,null,eco);check(JSON.stringify(menu.payload).includes('Transferir para empresa'),'Menu PIX empresarial no personagem 2');
 const companies=ctx({cid:'p38b2:ACC2:eco:pix_company'});await bot.p38Dispatch(companies,db,null,eco);check(JSON.stringify(companies.payload).includes('Cafeteria'),'Lista empresa cadastrada');
 const selection=ctx({kind:'select',cid:'p38b2:ACC2:eco:pix_company_recipient',vals:['EMP-1']});await bot.p38Dispatch(selection,db,null,eco);check(selection.modal.custom_id==='p38b2:ACC2:eco:pixform:empresa:EMP-1','Modal vinculado à conta 2');
 let p=await prep(2,'pixform:empresa:EMP-1',{valor:'100,00'});check(p.destTipo==='empresa'&&p.uid===A2,'Confirmação empresa e personagem 2');await confirm(2,p);check(data.economia.contas[A2].saldo===190000&&data.economia.contas[A].saldo===200000&&data.economia.empresas['EMP-1'].saldo===11000&&data.economia.contas[B].saldo===200000,'Débito e crédito separados');
 check(data.economia.movimentos.length===2&&data.economia.movimentos[1].empresa==='EMP-1','Dois lançamentos vinculados ao pagamento');
 await expect(()=>confirm(2,p),/expirado|processado/,'Não duplica confirmação');
 p=await prep(1,'pixform',{chave:'emppix-1',valor:'20,00'});await confirm(1,p);check(data.economia.contas[A].saldo===198000&&data.economia.empresas['EMP-1'].saldo===13000,'PIX pela chave da empresa');
 p=await prep(1,'pixform:empresa:EMP-1',{valor:'10,00'});data.economia.empresas['EMP-1'].statusRp='suspensa';await expect(()=>confirm(1,p),/suspensa/,'Bloqueia empresa suspensa na confirmação');delete data.economia.empresas['EMP-1'].statusRp;
 p=await prep(1,'pixform:empresa:EMP-1',{valor:'10,00'});data.economia.empresas['EMP-1'].judicialBlock={active:true};await expect(()=>confirm(1,p),/bloqueada/,'Bloqueio judicial no destino');delete data.economia.empresas['EMP-1'].judicialBlock;
 await expect(()=>prep(1,'pixform:empresa:EMP-1',{valor:'999999'}),/insuficiente/,'Saldo insuficiente');
 p=await prep(1,'pixform',{chave:'GRP-3',valor:'5,00'});await confirm(1,p);check(data.economia.contas[B].saldo===200500,'PIX pessoal antigo preservado');
 await expect(()=>prep(1,'pixform',{chave:'GRP-2',valor:'1,00'}),/próprios personagens/,'PIX entre próprios personagens continua proibido');
 const dis=bot.__load('disciplina'),role=cfg.POLICIAL_ROLE_IDS.PC,alto='1531391318914240664',samu='1531419369781985290',emp='1531416178793381929',fac='1531416010328899755';
 const raw=i=>JSON.stringify(i.payload||i.modal);
 const doclist=()=>Object.values(data.documentos);
 await expect(()=>docs.painel(ctx()),/autorização/,'Cidadão não administra documentos');
 const ap=ctx({id:ADMIN,roles:[adminRole]});await docs.painel(ap);check(raw(ap).includes('Emitir porte')&&raw(ap).includes('Vincular personagem')&&!raw(ap).includes('Emitir funcional')&&!raw(ap).includes('Registrar policial'),'Central automática, emissão manual somente porte');
 const fp=ctx({id:ADMIN,roles:[pf]});await docs.painel(fp);check(raw(fp).includes('Emitir porte')&&!raw(fp).includes('Vincular personagem'),'PF mantém apenas portes');
 live[B]=[role,alto,samu];docs.syncOwner(B,live[B]);check(doclist().filter(x=>x.uid===B&&x.tipo==='funcional').length===2,'Um RG, duas instituições geram duas funcionais');
 check(doclist().every(x=>x.cargo==='Alto Comando'&&x.v41Vinculo),'Alto Comando e vínculo identificado');
 const pc=doclist().find(x=>x.v41Instituicao==='PC');const samuDoc=doclist().find(x=>x.v41Instituicao==='SAMU');
 docs.syncOwner(B,live[B]);check(doclist().length===2,'Sincronização idempotente');
 live[B]=[role,samu];docs.syncOwner(B,live[B]);check(data.documentos[pc.id].cargo==='Integrante','Perda de Alto Comando atualiza classificação');
 db.update(d=>docs.change(d,pc.id,'suspender','Decisão administrativa',null,ADMIN));docs.syncOwner(B,live[B]);check(docs.state(data.documentos[pc.id])==='suspenso','Cargo não anula suspensão administrativa');
 live[B]=[samu];docs.syncOwner(B,live[B]);check(docs.state(data.documentos[pc.id])==='revogado'&&docs.state(data.documentos[samuDoc.id])==='ativo','Perda de PC não afeta SAMU');
 live[B]=[role,samu];docs.syncOwner(B,live[B]);check(docs.state(data.documentos[pc.id])==='suspenso','Retorno à corporação preserva suspensão');
 db.update(d=>docs.change(d,pc.id,'reativar','Decisão administrativa',null,ADMIN));check(docs.state(data.documentos[pc.id])==='ativo','Reativação autorizada');
 db.update(d=>docs.change(d,pc.id,'revogar','Decisão administrativa',null,ADMIN));docs.syncOwner(B,live[B]);check(docs.state(data.documentos[pc.id])==='revogado','Revogação manual preservada');
 live[A]=[pf,alto];docs.syncOwner(A,live[A]);check(!doclist().some(x=>x.uid===A||x.uid===A2)&&!data.v41Institucional[A].escolhas.PF,'Dois RGs exigem escolha');
 const offer=ctx({id:A,roles:live[A]});await docs.offerBinding(offer);check(raw(offer).includes('Funcional pendente'),'Autoatendimento privado pela consulta do próprio RG');
 const self=ctx({id:A,roles:live[A],cid:`f41:${A}:self`});await docs.bindDispatch(self);check(raw(self).includes('Polícia Federal'),'Seleção de instituição');
 const inst=ctx({id:A,roles:live[A],kind:'select',cid:`f41:${A}:inst:${A}:s`,vals:['PF']});await docs.bindDispatch(inst);check(raw(inst).includes('Personagem 2'),'Seletor dos dois personagens');
 const bind=ctx({id:A,roles:live[A],kind:'select',cid:`f41:${A}:rg:${A}:s:PF`,vals:[A2]});await docs.bindDispatch(bind);check(doclist().some(x=>x.uid===A2&&x.v41Instituicao==='PF')&&!doclist().some(x=>x.uid===A),'Vínculo exclusivo do RG 2');
 await expect(()=>docs.bindDispatch(bind),/indisponível/,'Não permite trocar RG pela repetição de controle');
 const unknown='555555555555555555';docs.syncOwner(unknown,[role,alto]);check(data.v41Institucional[unknown].alto&&!doclist().some(x=>x.uid===unknown),'Sem RG: identificação por cargo, sem funcional');
 db.update(d=>{d.rgs[unknown]={nome:'Novo cidadão',numero:'RP-99',status:'aprovado'}});docs.syncOwner(unknown,[role,alto]);check(doclist().some(x=>x.uid===unknown),'RG aprovado libera emissão');
 const stats=ctx({id:ADMIN,roles:[adminRole],cid:`doc39:home:${ADMIN}`});await docs.dispatch(stats);check(raw(stats).includes('Policiais ativos:** `3`')&&raw(stats).includes('Alto Comando:** `2`'),'Estatísticas por membros e Alto Comando');
 await expect(()=>docs.dispatch(ctx({id:ADMIN,roles:[adminRole],cid:`doc39:new:funcional:${ADMIN}`})),/automática/,'Bloqueia emissão funcional manual antiga');
 const permit=ctx({id:ADMIN,roles:[pf],kind:'modal',cid:`doc39:issue:porte:${ADMIN}:${A2}:${data.rgs[A2].numero}`,fields:{dias:'30',motivo:'Autorização RP'}});await docs.dispatch(permit);const porte=doclist().find(x=>x.tipo==='porte');check(porte&&porte.uid===A2,'Porte permanece manual por RG');
 const query=ctx({id:ADMIN,roles:[pf],kind:'command',options:{sub:'consultar',pessoa:{id:A},slot:2,commandName:'policial'}});await pol.command(query);check(raw(query).includes('Polícia Federal')&&raw(query).includes('Alto Comando')&&raw(query).includes('Porte de arma RP'),'Consulta policial integrada e atualizada');
 const list=ctx({id:ADMIN,roles:[adminRole],cid:`doc39:list:${ADMIN}`});await docs.dispatch(list);check(raw(list).includes(`<@${A}>`)&&raw(list).includes('Selecione a pessoa'),'Consulta por perfil preservada');
 const hist=ctx({id:ADMIN,roles:[adminRole],cid:`doc39:hist:${ADMIN}:${pc.id}:0`});await docs.dispatch(hist);check(raw(hist).includes('Decisão administrativa'),'Histórico de sanções preservado');
 const pSusp=ctx({id:ADMIN,roles:[pf],kind:'modal',cid:`doc39:apply:${ADMIN}:${porte.id}:suspender`,fields:{motivo:'Suspensão RP',dias:'3'}});await docs.dispatch(pSusp);check(docs.state(data.documentos[porte.id])==='suspenso','Suspensão do porte continua funcionando');
 const userCompany=ctx({id:B,kind:'command',options:{commandName:'empresa'}});await eco.command(userCompany);check(raw(userCompany).includes('Acesso exclusivo'),'Empresário sem cargo não acessa');
 const company=ctx({id:B,roles:[emp],kind:'command',options:{commandName:'empresa'}});await eco.command(company);check(raw(company).includes('Cafeteria'),'Cargo empresário e propriedade mantêm acesso');
 const staffCompany=ctx({id:ADMIN,roles:[adminRole],kind:'command',options:{commandName:'empresa'}});await eco.command(staffCompany);check(raw(staffCompany).includes('Consultar empresas'),'Staff acessa consulta sem ser empresário');
 const companyList=ctx({id:ADMIN,roles:[adminRole],cid:'eco:v41_companylist'});await eco.button(companyList);check(raw(companyList).includes('Cafeteria'),'Staff lista empresas');
 const noFac=ctx({id:B,kind:'command',options:{commandName:'faccao'}});await eco.command(noFac);check(raw(noFac).includes('Acesso exclusivo'),'Cidadão não acessa facção');
 const staffFac=ctx({id:ADMIN,roles:[adminRole],kind:'command',options:{commandName:'faccao'}});await eco.command(staffFac);check(raw(staffFac).includes('Consulta administrativa'),'Staff acessa consulta de facção sem cargo faccionado');
 await expect(()=>eco.button(ctx({id:B,cid:'eco:fahist'})),/Acesso exclusivo/,'Bloqueia botão antigo após remoção do cargo facção');
 await expect(()=>eco.modalHandler(ctx({id:B,kind:'modal',cid:'eco:empixform'})),/Acesso exclusivo/,'Bloqueia formulário empresarial antigo');
 await expect(()=>eco.select(ctx({id:B,kind:'select',cid:'eco:memberaddselect:EMP-1'})),/Acesso exclusivo/,'Bloqueia menu empresarial antigo');
 const moderator='1529658692004479127';const pp=ctx({id:ADMIN,roles:[adminRole]});await dis.panel(pp);check(raw(pp).includes('Central de punições')&&raw(pp).includes('Arquivar punição'),'Painel punição V2 direção');
 const mp=ctx({id:ADMIN,roles:[moderator]});await dis.panel(mp);check(raw(mp).includes('disabled":true'),'Moderador não recebe poderes de direção');
 await expect(()=>dis.panelDispatch(ctx({id:ADMIN,roles:[moderator],cid:`p41:${ADMIN}:remove`})),/direção/,'Remoção exige direção');
 const pick=ctx({id:ADMIN,roles:[moderator],cid:`p41:${ADMIN}:apply`});await dis.panelDispatch(pick);check(raw(pick).includes('Selecione o membro'),'Seleção de perfil para punir');
 const kind=ctx({id:ADMIN,roles:[moderator],kind:'user',cid:`p41:${ADMIN}:member:apply`,vals:[A]});await dis.panelDispatch(kind);check(raw(kind).includes('Advertência escrita')&&!raw(kind).includes('Banimento permanente'),'Tipos filtrados pela hierarquia');
 const qty=ctx({id:ADMIN,roles:[moderator],kind:'select',cid:`p41:${ADMIN}:type:${A}`,vals:['escrita']});await dis.panelDispatch(qty);check(raw(qty).includes('Quantidade de advertências'),'Quantidades 1 a 4');
 const draft=ctx({id:ADMIN,roles:[moderator],kind:'select',cid:`p41:${ADMIN}:qty:${A}`,vals:['2']});await dis.panelDispatch(draft);check(raw(draft).includes('Relatório disciplinar')&&raw(draft).includes('provas')&&Object.values(data.disciplina.rascunhos).at(-1).quantidade===2,'Reutiliza formulário e provas V40');
 const archive=ctx({id:ADMIN,roles:[adminRole],kind:'user',cid:`p41:${ADMIN}:member:archive`,vals:[A]});await dis.panelDispatch(archive);check(raw(archive).includes('Arquivar Punição'),'Arquivamento reutiliza fluxo existente');
 const histp=ctx({id:ADMIN,roles:[moderator],kind:'user',cid:`p41:${ADMIN}:member:history`,vals:[A]});await dis.panelDispatch(histp);check(raw(histp).includes('Histórico Disciplinar'),'Histórico via painel');
 await expect(()=>dis.panelDispatch(ctx({id:B,roles:[adminRole],cid:`p41:${ADMIN}:refresh`})),/outro usuário/,'Painel de punições restrito ao autor');
 // Existing manual functional record with a recognized institution must preserve its administrative restrictions.
 const legacyOwner='666666666666666666';db.update(d=>{d.rgs[legacyOwner]={nome:'Legado',numero:'LEG-1',status:'aprovado'};const x=docs.issue(d,{t:'funcional',uid:legacyOwner,number:'LEG-1',actor:ADMIN,instituicao:'Polícia Civil (PCRS)',cargo:'Delegado',matricula:'M-1',prazo:null,motivo:'Emissão anterior'});docs.change(d,x.id,'suspender','Suspensão anterior',null,ADMIN);});docs.syncOwner(legacyOwner,[role]);const legacy=doclist().find(x=>x.uid===legacyOwner);check(legacy.v41Instituicao==='PC'&&legacy.matricula==='M-1'&&docs.state(legacy)==='suspenso'&&legacy.historico.some(h=>h.motivo==='Suspensão anterior'),'Migração preserva matrícula e sanção de funcional antiga');
 const source=require('node:fs').readFileSync(require.resolve('./bot'),'utf8');check(source.includes("const G41='1517613922054701208'")&&source.includes('await g.commands.set(definitions)')&&source.includes('await client.application.commands.set([])'),'Registro exclusivo no servidor e limpeza global (inspeção estática)');
 check(source.includes('if(i.guildId!==G41)')&&source.includes('GatewayIntentBits.GuildMembers')&&source.includes('Events.GuildMemberUpdate'),'Filtro de servidor e eventos de cargos (inspeção estática)');
 check(source.includes('return [hist]; // V41')&&source.includes("setName('punicao').setDescription('Central disciplinar da staff')"),'Comandos antigos substituídos por painel (inspeção estática)');
 console.log('Total:',n);
})().catch(e=>{console.error(e);process.exitCode=1;});
