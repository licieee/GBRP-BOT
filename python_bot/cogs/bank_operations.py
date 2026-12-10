"""Administrative, payroll, company and faction transactions."""

import hashlib
import json
import re
from datetime import datetime, timedelta

from .bank_markets import DAY, TICK, WEEK, active_fixed, cancel_order, integer, markets, match_orders, redeem_fixed, update_quotes
from .economy import (
    MAX_BALANCE, ZONE, account_for, available, company_status, credit, debit, economy,
    fines_for, identifier, ledger, locked,
)
from .rg import CharacterError
from .rg_photo import eligible, owner_and_slot, timestamp

LEVELS = {"baixa": (5_000_000, 5000), "media": (25_000_000, 15_000), "alta": (100_000_000, 30_000)}
CONVERTING = {"processando", "retido", "aguardando_desbloqueio", "aguardando_empresa"}


# Fingerprint of the inconsistent owner, account, old RG and approved RG from the V46.1 snapshot.
VERIFIED_RG_REBIND = "dc6419ea7306840e595ea97135fb281837cf36d4b4dca62369e794feb43164b5"


def legacy_rg_binding(state, key=None):
    accounts = state.get("economia", {}).get("contas", {})
    profiles = state.get("rgs", {})
    candidates = accounts.items() if key is None else [(key, accounts.get(key))]
    for uid, account in candidates:
        rg = profiles.get(uid)
        if not account or str(account.get("uid")) != uid or not eligible(rg):
            continue
        old, approved = str(account.get("rg") or ""), str(rg["numero"])
        if not old or old == approved or not rg.get("nome") or account.get("nome") != rg["nome"]:
            continue
        signature = json.dumps([uid, str(account.get("numero") or ""), old, approved], separators=(",", ":"))
        if hashlib.sha256(signature.encode()).hexdigest() != VERIFIED_RG_REBIND:
            continue
        if any(k != uid and str(p.get("numero")) in {old, approved} for k, p in profiles.items()):
            continue
        if any(k != uid and str(a.get("rg")) in {old, approved} for k, a in accounts.items()):
            continue
        return uid, rg["numero"]
    return None


async def repair_legacy_rg_binding(store, state, key=None):
    binding = legacy_rg_binding(state, key)
    if binding is None:
        return False
    uid, number = binding

    def repair(current):
        if legacy_rg_binding(current, uid) != binding:
            return False
        current["economia"]["contas"][uid]["rg"] = number
        return True

    return await store.update(repair, backup="vinculo RG Banrisul")



def personal_account(state, key, number=None):
    account = account_for(economy(state), key, number)
    rg = state.get("rgs", {}).get(key)
    if not eligible(rg):
        raise CharacterError("Este personagem precisa de um RG aprovado para acessar o Banrisul.")
    if str(rg["numero"]) != str(account.get("rg")):
        raise CharacterError("Seu RG está aprovado, mas a conta está vinculada a outro número de RG. Procure a administração.")
    return account


def pay_fine(state, key, number, code, amount):
    account = personal_account(state, key, number)
    row = next((r for r in fines_for(state, key, account["rg"]) if str(r["id"]) == code), None)
    if not row or row.get("valor_centavos") != amount:
        raise CharacterError("A multa já foi paga ou mudou. Atualize a central de multas.")
    debit(account, amount)
    tx = ledger(economy(state), "multa", key, -amount, conta=number, codigo=code)
    row.update(situacao="encerrado", pago_em=timestamp(), recibo=tx["id"])
    return tx


def close_account(state, key, number, actor, reason):
    e = economy(state)
    account = account_for(e, key, number)
    z = markets(e)
    now = timestamp()
    for order_id, order in e["ordens"].items():
        if str(order.get("uid")) == key and order.get("status") == "aberta" and str(order.get("conta", number)) == number:
            cancel_order(e, key, number, order_id)
    for pending in e["pendencias"].values():
        if pending.get("status") not in {"pendente", "preenchendo", "agendado"} or pending.get("tipo") == "dividendo":
            continue
        if key in {str(pending.get("uid")), str(pending.get("dest")), *map(str, pending.get("users") or [])}:
            pending.update(status="cancelado", canceladoEm=now, canceladoPor=actor, motivoCancelamento=reason)
    for row in e["lavagens"].values():
        if str(row["uid"]) == key and row.get("status") in CONVERTING:
            row.update(status="cancelado", canceladoEm=now, motivoCancelamento=reason)
    stock_archive = {}
    for ticker, asset in e["ativos"].items():
        units = asset.get("holders", {}).pop(key, 0)
        asset.get("custoInicial", {}).pop(key, None)
        if units:
            asset["sistema"] = asset.get("sistema", 0) + units
            stock_archive[ticker] = dict(quantidade=units, cotacao=asset["preco"])
    for application in active_fixed(z, key, number):
        application.update(status="encerrada", encerradoEm=now)
    wallet = z["wallets"].pop(key, {})
    for warrant in e["autorizacoesBancarias"].values():
        if warrant.get("tipo") == "pessoa" and str(warrant.get("alvo")) == key and warrant.get("ativo"):
            warrant.update(ativo=False, revogadoEm=now, revogadoPor=actor, motivoRevogacao=reason)
    player = state.get("cassinoRecreativo", {}).get("jogadores", {}).get(key, {})
    if player.get("mao", {}).get("conta") == account["numero"]:
        player.pop("mao")
    tx = ledger(e, "encerramento_conta", key, -account["saldo"], conta=number, admin=actor, motivo=reason)
    prior = e["contasEncerradas"].get(key)
    if prior:
        e["contasEncerradas"].setdefault(f"{key}:{prior['numero']}", prior)
    e["contasEncerradas"][key] = {
        **account, "em": now, "admin": actor, "motivo": reason, "recibo": tx["id"],
        "carteira": wallet, "acoes": stock_archive,
    }
    e.setdefault("v38HistoryCutoff", {})[key] = now + 1
    e.get("creditosPendentesExclusao", {}).pop(key, None)
    del e["contas"][key]
    return tx


def salary_cycle(config, now):
    local = datetime.fromtimestamp(now / 1000, ZONE)
    hour, minute = map(int, config["hora"].split(":"))
    days = ((local.weekday() + 1) - config["dia"]) % 7
    cycle = local.replace(hour=hour, minute=minute, second=0, microsecond=0) - timedelta(days=days)
    if cycle > local:
        cycle -= timedelta(days=7)
    return int(cycle.timestamp()) * 1000


def salary_offer(config, roles):
    return max(((role, row["valor"]) for role, row in config["cargos"].items() if role in roles and row["valor"] > 0),
               key=lambda pair: (pair[1], pair[0]), default=(None, 0))


def pay_salary(state, key, roles, now, *, manual=False):
    e = economy(state)
    cfg = markets(e)["salarios"]
    if owner_and_slot(key)[1] != 1 or (not manual and (not cfg["ativo"] or now < (cfg["inicio"] or 0))):
        return None
    account = e["contas"].get(key)
    rg = state.get("rgs", {}).get(key)
    if not account or locked(account) or not eligible(rg) or str(account["rg"]) != str(rg["numero"]):
        return None
    cycle = salary_cycle(cfg, now)
    prev = cfg["registros"].get(key, {})
    if prev.get("ciclo") == cycle or prev and prev["em"] < (cfg.get("alteradoEm") or 0) and now - prev["em"] < WEEK:
        return None
    role, salary = salary_offer(cfg, roles)
    if not role or account["saldo"] + salary > MAX_BALANCE:
        return None
    credit(account, salary)
    tx = ledger(e, "salario_semanal", key, salary, conta=str(account["numero"]), cargo=role, ciclo=cycle, manual=manual)
    cfg["registros"][key] = dict(uid=key, role=role, valor=salary, ciclo=cycle, em=now, recibo=tx["id"])
    return tx


def company_access(company, uid):
    if str(company.get("owner")) == uid:
        return "titular"
    if uid in map(str, company.get("membros") or ()):
        return "membro"
    return None


def company_for(e, company_id):
    row = e["empresas"].get(company_id)
    if company_status(row) == "encerrada":
        raise CharacterError("Empresa não encontrada ou encerrada.")
    return row


def register_company(e, owner, name, sector, activity="media"):
    if activity not in LEVELS:
        raise CharacterError("Informe baixa, media ou alta para a atividade.")
    if any(company_status(c) != "encerrada" and str(c["nome"]).casefold() == name.casefold() for c in e["empresas"].values()):
        raise CharacterError("Já existe empresa ativa com esse nome.")
    code = identifier("EMP")
    company = dict(id=code, owner=owner, nome=name, setor=sector, atividadeRp=activity, membros=[],
                   numero=identifier("CON"), agencia="0001", pix=identifier("GRP"), statusRp="ativa",
                   saldo=0, bloqueado=0, reservado=0, criado=timestamp())
    e["empresas"][code] = company
    return company


def has_dividends(e, company):
    return any(x.get("empresa") == company and x.get("tipo") == "dividendo"
               and x.get("status") in {"pendente", "agendado"} for x in e["pendencias"].values())


def delist(e, ticker):
    a = e["ativos"].get(ticker)
    if not a:
        raise CharacterError("Ativo não encontrado.")
    if any(a.get("holders", {}).values()) or a.get("reserva") or has_dividends(e, a.get("empresa")) or any(
        row.get("status") == "aberta" and row.get("ticker") == ticker for row in e["ordens"].values()
    ):
        raise CharacterError("Regularize posições, ordens, reservas e dividendos antes da deslistagem.")
    e["ativosEncerrados"][ticker] = {**a, "encerradoEm": timestamp()}
    if c := e["empresas"].get(a.get("empresa")):
        c["ticker"] = None
    del e["ativos"][ticker]


def list_asset(e, cid, ticker, shares, price, float_bps):
    c = company_for(e, cid)
    if c.get("ticker") or c.get("tipoRp") == "fantasma" or ticker in e["ativos"] or ticker in e["ativosEncerrados"]:
        raise CharacterError("Empresa ou ticker indisponível para listagem.")
    if not re.fullmatch(r"[A-Z][A-Z0-9]{2,7}", ticker):
        raise CharacterError("Use um ticker de 3 a 8 caracteres iniciado por uma letra.")
    integer(shares * price, 1, MAX_BALANCE)
    offered = integer(shares * integer(float_bps, 1, 7500) // 10_000, 1, shares - 1)
    owner = str(c["owner"])
    if owner not in e["contas"]:
        raise CharacterError("O proprietário precisa da conta bancária do primeiro personagem.")
    e["ativos"][ticker] = dict(ticker=ticker, empresa=cid, nome=c["nome"], total=shares, mercado=offered, sistema=offered,
                               preco=price, precoInicial=price, holders={owner: shares - offered}, reserva=0,
                               custoInicial={owner: dict(quantidade=shares-offered, valor=(shares-offered)*price)},
                               caixaMercado=min(50_000_000, price * offered), suspenso=False, ultima=timestamp())
    c["ticker"] = ticker


def request_dividend(e, cid, amount, actor, *, automatic=False, hour=None):
    c = company_for(e, cid)
    integer(amount, 1, MAX_BALANCE)
    if hour is not None and not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", hour):
        raise CharacterError("Informe o horário de Brasília no formato HH:MM.")
    if not c.get("ticker") or company_status(c) != "ativa" or has_dividends(e, cid) or available(c) < amount:
        raise CharacterError("Empresa sem ativo, caixa disponível ou já com pedido em aberto.")
    code = identifier("DIV")
    row = dict(id=code, tipo="dividendo", empresa=cid, ticker=c["ticker"], valor=amount, uid=actor,
               status="agendado" if automatic else "pendente", criado=timestamp())
    if hour is not None:
        row["horario"] = hour
    if automatic:
        c["reservado"] = c.get("reservado", 0) + amount
    e["pendencias"][code] = row
    return row


def decide_dividend(e, code, approve, actor):
    row = e["pendencias"].get(code)
    if not row or row.get("tipo") != "dividendo" or row.get("status") not in {"pendente", "agendado"}:
        raise CharacterError("Pedido de dividendos indisponível.")
    c = company_for(e, row["empresa"])
    if approve:
        if row["status"] != "pendente" or company_status(c) != "ativa" or available(c) < row["valor"]:
            raise CharacterError("Pedido já aprovado, ou caixa indisponível.")
        c["reservado"] = c.get("reservado", 0) + row["valor"]
        now = timestamp()
        row.update(status="agendado", aprovadoPor=actor, aprovadoEm=now)
        if row.get("horario"):
            local = datetime.fromtimestamp(now / 1000, ZONE)
            row.update(inicioDia=str(local.date()), esperarAmanha=local.strftime("%H:%M") > row["horario"])
    else:
        if row["status"] == "agendado":
            c["reservado"] = max(0, c.get("reservado", 0) - row["valor"])
        row.update(status="cancelado", canceladoPor=actor, canceladoEm=timestamp())
    return row


def settle_dividend(e, row, now):
    c, asset = e["empresas"].get(row["empresa"]), e["ativos"].get(row["ticker"])
    if not asset or company_status(c) != "ativa" or locked(c) or asset.get("suspenso") or row["valor"] > min(c["saldo"], c.get("reservado", 0)):
        return []
    if row.get("horario"):
        local = datetime.fromtimestamp(now / 1000, ZONE)
        if local.strftime("%H:%M") < row["horario"] or row.get("esperarAmanha") and str(local.date()) == row.get("inicioDia"):
            return []
    total = row["valor"]
    if "acionistasBase" not in row:
        row.setdefault("dataBase", now)
        row["acoesBase"] = asset["total"]
        row["acionistasBase"] = {key: dict(conta=str(e["contas"][key]["numero"]), quantidade=q)
                                for key, q in asset.get("holders", {}).items() if key in e["contas"] and q > 0}
    eligible_holders = []
    for key, position in row["acionistasBase"].items():
        account = e["contas"].get(key)
        if account and str(account["numero"]) == position["conta"]:
            eligible_holders.append((key, account, total * position["quantidade"] // row["acoesBase"]))
    if any(amount and (locked(a) or a["saldo"] + amount > MAX_BALANCE) for _, a, amount in eligible_holders):
        return []
    paid = sum(amount for _, _, amount in eligible_holders)
    if not 0 <= paid <= total:
        return []
    c["reservado"] -= total
    c["saldo"] -= paid
    row.update(status="distribuido", pagoEm=now, pago=paid)
    receipts = [ledger(e, "dividendo_empresa", str(c["owner"]), -paid, empresa=row["empresa"], solicitacao=row["id"])]
    for key, account, amount in eligible_holders:
        if amount:
            credit(account, amount)
            receipts.append(ledger(e, "dividendo", key, amount, conta=str(account["numero"]), ticker=row["ticker"], solicitacao=row["id"]))
    return receipts


def faction_suspended(state, key, now):
    owner, _ = owner_and_slot(key)
    return any(
        row.get("tipo") == "suspensao" and str(row.get("alvo")) == str(owner)
        and row.get("estado") == "ativa" and not (row.get("revogada") or row.get("arquivada") or row.get("encerradaEm"))
        and (not (end := row.get("prazoEm") or row.get("terminaEm") or row.get("encerraEm")) or end > now)
        for row in state.get("disciplina", {}).get("registros", {}).values()
    )


def conversion_company_access(company, actor):
    if company_status(company) == "ativa":
        return company_access(company, str(actor))
    return None


def start_conversion(state, key, number, cid, amount, actor, now):
    e = economy(state)
    a = personal_account(state, key, number)
    c = company_for(e, cid)
    if (str(owner_and_slot(key)[0]) != str(actor) or locked(a) or a.get("carteiraFaccaoRemovidaEm")
            or faction_suspended(state, key, now) or not conversion_company_access(c, actor)):
        raise CharacterError("Conta, carteira ou empresa sem autorização para a operação.")
    if any(row.get("status") in CONVERTING and (str(row["uid"]) == key or row["empresa"] == cid)
           for row in e["lavagens"].values()):
        raise CharacterError("Já há um processamento ativo para a conta ou empresa.")
    day = datetime.fromtimestamp(now / 1000, ZONE).date().isoformat()
    used = c.get("volumeDiaRp", 0) if c.get("diaOperacoesRp") == day else 0
    max_daily, _ = LEVELS.get(c.get("atividadeRp"), LEVELS["media"])
    if not 0 < amount <= min(a.get("sujo", 0), max_daily - used):
        raise CharacterError("Créditos de facção insuficientes ou capacidade diária excedida.")
    fee = integer(e["config"].get("taxaLavagem", 15), 0, 95)
    net = integer(amount * (100 - fee) // 100, 1, MAX_BALANCE - a["saldo"])
    code = identifier("RP")
    row = dict(id=code, uid=key, conta=number, empresa=cid, empresaNome=c["nome"], valor=amount, liquido=net,
               status="processando", inicio=now, termino=now+3*TICK, totalParcelas=3, intervaloMs=TICK,
               parcelasPagas=0, creditado=0, taxa=fee)
    c.update(diaOperacoesRp=day, volumeDiaRp=used+amount, ultimaOperacaoRp=now)
    c.setdefault("primeiraOperacaoRp", now)
    if not c.get("proximaManutencaoRp"):
        c["proximaManutencaoRp"] = now + WEEK
    a["sujo"] -= amount
    e["lavagens"][code] = row
    ledger(e, "lavagem_reservada", key, -amount, conta=number, operacao=code, moeda="suja")
    return row


def conversion_steps(row, now):
    count = row.get("totalParcelas") or 6
    delay = row.get("intervaloMs") or TICK
    return count, min(count, max(0, (now - row["inicio"]) // delay))


def cancel_conversion(e, row, now, actor, *, refund=True):
    if row.get("status") not in CONVERTING:
        raise CharacterError("Processamento já encerrado.")
    key = str(row["uid"])
    a = account_for(e, key, str(row["conta"]) if row.get("conta") else None)
    count, _ = conversion_steps(row, now)
    refund_amount = row["valor"] - row["valor"] * row.get("parcelasPagas", 0) // count if refund else 0
    a["sujo"] = integer(a.get("sujo", 0) + refund_amount, 0, MAX_BALANCE)
    row.update(status="cancelado", canceladoEm=now, canceladoPor=actor)
    return ledger(e, "operacao_rp_cancelada", key, refund_amount, conta=str(a["numero"]), operacao=row["id"], moeda="suja")


def settle_conversion(e, row, now, *, suspended=False):
    key = str(row["uid"])
    a, company = e["contas"].get(key), e["empresas"].get(row["empresa"])
    if not a or row.get("conta") and str(a["numero"]) != str(row["conta"]):
        row["status"] = "cancelado"
        return []
    count, due = conversion_steps(row, now)
    if due <= row.get("parcelasPagas", 0):
        return []
    gross = row["liquido"] * due // count
    amount = gross - (row.get("creditado") or 0)
    fee = row["valor"] - row["liquido"]
    if (locked(a) or suspended or company_status(company) != "ativa" or not 0 <= amount <= MAX_BALANCE - a["saldo"]
            or due == count and fee > MAX_BALANCE - company["saldo"]):
        row["status"] = "retido"
        return []
    receipts = []
    for step in range(row.get("parcelasPagas", 0) + 1, due + 1):
        total = row["liquido"] * step // count
        part = total - (row.get("creditado") or 0)
        credit(a, part)
        row.update(creditado=total, parcelasPagas=step)
        receipts.append(ledger(e, "lavagem_parcela", key, part, conta=str(a["numero"]), operacao=row["id"], parcela=step))
    row["status"] = "concluido" if due == count else "processando"
    if due == count:
        row["finalizadoEm"] = now
        credit(company, fee)
        company["lavagensRp"] = company.get("lavagensRp", 0) + 1
        company["volumeLavagemRp"] = company.get("volumeLavagemRp", 0) + row["valor"]
        receipts.append(ledger(e, "comissao_empresa_rp", str(company["owner"]), fee,
                               empresa=company["id"], operacao=row["id"]))
        alert = dict(id=identifier("EVT"), empresa=company["id"], operacao=row["id"], em=now,
                     tipo="Revisão de evento econômico RP", status="pendente", avisarInteligencia=True)
        e["eventosRp"][alert["id"]] = alert
    return receipts


def tick(state, now):
    e = economy(state)
    z = markets(e)
    receipts = []
    publish = update_quotes(e, now)
    for code, order in e["ordens"].items():
        key = str(order.get("uid"))
        if order.get("status") == "aberta" and order.get("expira") and order["expira"] <= now and key in e["contas"]:
            a = e["contas"][key]
            if str(order.get("conta", a["numero"])) == str(a["numero"]):
                receipts.append(cancel_order(e, key, str(a["numero"]), code, "expirada"))
    receipts.extend(match_orders(state, e))
    for item in z["renda"].values():
        key = str(item["uid"])
        a = e["contas"].get(key)
        if item["status"] != "ativa" or not item["dias"] or item["em"] + item["dias"] * DAY > now:
            continue
        if a and str(a["numero"]) == str(item["conta"]) and not locked(a):
            try:
                receipts.append(redeem_fixed(e, key, str(a["numero"]), item["id"], now))
            except CharacterError:
                continue
    for asset in e["ativos"].values():
        if not asset.get("suspenso") and asset.get("dividendoAutomatico") and (asset.get("proximoDiv") or 0) <= now:
            try:
                request_dividend(e, asset["empresa"], asset["dividendoAutomatico"], "sistema", automatic=True)
            except CharacterError:
                continue
            asset["proximoDiv"] = now + (asset.get("intervaloDivMs") or WEEK)
    for row in e["pendencias"].values():
        if row.get("tipo") == "dividendo" and row.get("status") == "agendado":
            receipts.extend(settle_dividend(e, row, now))
    for c in e["empresas"].values():
        if company_status(c) not in {"ativa", "manutenção pendente"}:
            continue
        due = c.get("proximaManutencaoRp") or 0
        if due and due <= now:
            weeks = (now - due) // WEEK + 1
            cost = LEVELS.get(c.get("atividadeRp"), LEVELS["media"])[1] * weeks
            c.update(dividaManutencao=min(MAX_BALANCE, c.get("dividaManutencao", 0) + cost), proximaManutencaoRp=due + weeks*WEEK)
        paid = min(c.get("dividaManutencao", 0), available(c))
        if paid:
            debit(c, paid)
            c["dividaManutencao"] -= paid
            receipts.append(ledger(e, "manutencao_empresa", str(c["owner"]), -paid, empresa=c["id"]))
    for row in e["lavagens"].values():
        if row.get("status") in CONVERTING:
            receipts.extend(settle_conversion(e, row, now, suspended=faction_suspended(state, str(row["uid"]), now)))
    return publish, receipts
