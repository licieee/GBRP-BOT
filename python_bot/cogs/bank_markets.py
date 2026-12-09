"""Centavo and fractional-unit accounting for Banrisul investments."""

import re
from random import SystemRandom

from .economy import MAX_BALANCE, account_for, bank_history, credit, debit, identifier, ledger, locked
from .rg import CharacterError
from .rg_photo import timestamp

DAY = 86_400_000
WEEK = 7 * DAY
TICK = 300_000
SCALE = 1_000_000
PRODUCTS = {"POUP": ("Poupança", 30), "CDB": ("CDB", 50), "LCI": ("LCI", 40),
            "LCA": ("LCA", 40), "TES": ("Tesouro Municipal", 60)}
TERMS = (7, 15, 30, 60, 90)
COINS = {"BTC": ("Bitcoin RP", 57_855_000), "ETH": ("Ethereum RP", 2_063_600),
         "GRC": ("Gramado Coin", 15_000), "SOL": ("Solana RP", 117_200), "USDR": ("Dollar RP", 619)}
RNG = SystemRandom()


def markets(e):
    if "v35" not in e:
        e["v35"] = dict(coins={code: new_coin(name, price) for code, (name, price) in COINS.items()})
    z = e["v35"]
    for name in ("renda", "wallets", "coins"):
        z.setdefault(name, {})
    rates = z.setdefault("taxas", {})
    for key, (_, bps) in PRODUCTS.items():
        rates.setdefault(key, bps)
    z.setdefault("fee", 50)
    salary = z.setdefault("salarios", {})
    for key, default in (("cargos", {}), ("registros", {}), ("tentativas", {}),
                         ("ativo", False), ("dia", 0), ("hora", "00:00"), ("inicio", 0)):
        salary.setdefault(key, default)
    return z


def new_coin(name, price):
    now = timestamp()
    return dict(nome=name, preco=price, anterior=price, ultima=now, vol=35,
                historico=[dict(em=now, preco=price)], suspenso=False)


def integer(value, lower, upper):
    if not re.fullmatch(r"[0-9]{1,16}", str(value)) or not lower <= int(value) <= upper:
        raise CharacterError(f"Informe um número inteiro entre {lower} e {upper}.")
    return int(value)


def basis_points(value, maximum=1000):
    match = re.fullmatch(r"([0-9]{1,3})(?:[,.]([0-9]{1,2}))?", value)
    if not match:
        raise CharacterError("Informe uma taxa percentual com até duas casas decimais.")
    return integer(int(match[1]) * 100 + int((match[2] or "").ljust(2, "0")), 0, maximum)


def quantity(value):
    match = re.fullmatch(r"([0-9]{1,9})(?:[,.]([0-9]{1,6}))?", value)
    if not match:
        raise CharacterError("Informe uma quantidade com até seis casas decimais.")
    return integer(int(match[1]) * SCALE + int((match[2] or "").ljust(6, "0")), 1, MAX_BALANCE)


def qty_text(units):
    whole, fraction = divmod(units, SCALE)
    return f"{whole},{fraction:06}".rstrip("0").rstrip(",")


def active_fixed(z, key, number):
    return [p for p in z["renda"].values() if str(p.get("uid")) == key
            and str(p.get("conta")) == number and p.get("status") == "ativa"]


def fixed_value(product, now):
    days = min(product["dias"] or 365, max(0, (now - product["em"]) // DAY))
    return product["valor"] * (10_000 + product["bps"]) ** days // 10_000 ** days


def redemption_value(product, now):
    if product["dias"] and now < product["em"] + product["dias"] * DAY:
        return product["valor"]
    return fixed_value(product, now)


def apply_fixed(e, key, number, product, days, amount, bps, now):
    z = markets(e)
    if product not in PRODUCTS or days not in ((0,) if product == "POUP" else TERMS) or bps != z["taxas"][product]:
        raise CharacterError("Produto, taxa ou prazo mudou. Gere uma nova cotação.")
    account = account_for(e, key, number)
    code = identifier("INV")
    item = dict(id=code, uid=key, conta=number, produto=product, dias=days, valor=amount, bps=bps, em=now, status="ativa")
    if fixed_value(item, now + (days or 365) * DAY) > MAX_BALANCE:
        raise CharacterError("O valor futuro excede o limite da conta.")
    debit(account, amount)
    z["renda"][code] = item
    return ledger(e, "aplicacao_nova", key, -amount, conta=number, aplicacao=code, produto=product)


def redeem_fixed(e, key, number, code, now, expected=None):
    z = markets(e)
    account = account_for(e, key, number)
    item = z["renda"].get(code)
    if not item or item not in active_fixed(z, key, number):
        raise CharacterError("Aplicação ativa não encontrada nesta conta.")
    amount = redemption_value(item, now)
    if expected is not None and expected != amount:
        raise CharacterError("O valor de resgate mudou. Atualize a aplicação.")
    credit(account, amount)
    item.update(status="resgatada", resgateEm=now, resgatado=amount)
    return ledger(e, "aplicacao_resgate", key, amount, conta=number, aplicacao=code, rendimento=amount - item["valor"])


def cancel_order(e, key, number, code, status="cancelada"):
    account = account_for(e, key, number)
    order = e["ordens"].get(code)
    if not order or order.get("status") != "aberta" or str(order["uid"]) != key or str(order.get("conta", number)) != number:
        raise CharacterError("Ordem aberta não encontrada nesta conta.")
    release = min(account.get("reservado", 0), order["resto"] * order["preco"]) if order["lado"] == "compra" else 0
    account["reservado"] = account.get("reservado", 0) - release
    order.update(status=status, canceladoEm=timestamp())
    return ledger(e, "ordem_" + status, key, 0, conta=number, ordem=code, liberado=release)


def asset_inventory(asset):
    capacity = max(0, asset.get("total", 0) - sum(asset.get("holders", {}).values()) - (asset.get("reserva") or 0))
    return max(0, min(asset.get("sistema", 0), capacity))


def trade_shares(e, key, number, ticker, buying, units, quote):
    account = account_for(e, key, number)
    asset = e["ativos"].get(ticker)
    if not asset or asset.get("suspenso") or asset["preco"] != quote:
        raise CharacterError("Ativo indisponível ou cotação alterada. Atualize o mercado.")
    total = integer(quote * integer(units, 1, 10_000_000), 1, MAX_BALANCE)
    holders = asset.setdefault("holders", {})
    held = holders.get(key, 0)
    cash = asset.get("caixaMercado", 0)
    if buying:
        if units > asset_inventory(asset) or cash + total > MAX_BALANCE:
            raise CharacterError("Quantidade indisponível no mercado ou caixa fora do limite.")
        debit(account, total)
    else:
        reserved = sum(o["resto"] for o in e["ordens"].values()
                       if o["status"] == "aberta" and str(o["uid"]) == key and o["ticker"] == ticker and o["lado"] == "venda")
        if units > held - reserved or total > cash:
            raise CharacterError("Quantidade livre ou caixa de recompra insuficiente. Confira suas ordens antigas.")
        credit(account, total)
    sign = 1 if buying else -1
    holders[key] = held + units * sign
    asset["sistema"] = asset.get("sistema", 0) - units * sign
    asset["caixaMercado"] = cash + total * sign
    return ledger(e, "compra_bvg" if buying else "venda_bvg", key, -total * sign, conta=number,
                  ticker=ticker, quantidade=units, preco=quote)


def coin_total(price, units, bps, buying):
    gross = (price * units + (SCALE - 1 if buying else 0)) // SCALE
    fee = (gross * bps + 9999) // 10_000
    return integer(gross + fee if buying else gross - fee, 1, MAX_BALANCE), fee


def trade_coin(e, key, number, ticker, operation, units, quote, bps, target=None):
    account = account_for(e, key, number)
    z = markets(e)
    coin = z["coins"].get(ticker)
    integer(units, 1, MAX_BALANCE)
    if not coin or coin.get("suspenso") or coin["preco"] != quote or z["fee"] != bps:
        raise CharacterError("Moeda, taxa ou cotação alterada. Atualize o mercado.")
    if locked(account):
        raise CharacterError("A conta está bloqueada.")
    wallet = z["wallets"].setdefault(key, {})
    position = wallet.get(ticker, {"q": 0, "cost": 0})
    held = position["q"]
    tx_amount = fee = 0
    extra = {}
    if operation == "compra":
        tx_amount, fee = coin_total(quote, units, bps, True)
        new_q, new_cost = integer(held + units, 1, MAX_BALANCE), integer(position["cost"] + tx_amount, 1, MAX_BALANCE)
        debit(account, tx_amount)
        wallet[ticker] = dict(q=new_q, cost=new_cost)
        tx_amount = -tx_amount
    else:
        if units > held:
            raise CharacterError("Quantidade insuficiente na carteira.")
        basis = position["cost"] * units // held
        if operation == "venda":
            tx_amount, fee = coin_total(quote, units, bps, False)
            credit(account, tx_amount)
            extra["resultado"] = tx_amount - basis
        elif operation == "transferencia":
            dest, dest_number = target
            receiver = account_for(e, dest, dest_number)
            if dest == key or locked(receiver):
                raise CharacterError("Carteira de destino inválida ou bloqueada.")
            received = z["wallets"].setdefault(dest, {}).get(ticker, {"q": 0, "cost": 0})
            value = quote * units // SCALE
            fee = (value * bps + 9999) // 10_000
            new_q = integer(received["q"] + units, 1, MAX_BALANCE)
            new_cost = integer(received["cost"] + value, 0, MAX_BALANCE)
            if fee:
                debit(account, fee)
            z["wallets"][dest][ticker] = dict(q=new_q, cost=new_cost)
            tx_amount = -fee
            extra["para"] = dest
        else:
            raise CharacterError("Operação inválida.")
        wallet[ticker] = dict(q=held - units, cost=position["cost"] - basis)
    receipt = ledger(e, "cripto_" + operation, key, tx_amount, conta=number, moeda=ticker, quantidade=units, taxa=fee, **extra)
    if operation == "transferencia":
        ledger(e, "cripto_recebida", target[0], 0, conta=target[1], moeda=ticker,
               quantidade=units, de=key, ref=receipt["id"])
    return receipt


def portfolio(e, key, now, history=None):
    account = account_for(e, key)
    z = markets(e)
    history = bank_history(e, key) if history is None else history
    shares = {}
    dividends = sum(row["valor"] for row in history if row["tipo"] == "dividendo")
    for ticker, asset in e["ativos"].items():
        origin = (asset.get("custoInicial") or {}).get(key, {})
        count, cost, realized, partial = origin.get("quantidade", 0), origin.get("valor", 0), 0, False
        current = asset.get("holders", {}).get(key, 0)
        for row in history:
            if row.get("ticker") != ticker:
                continue
            units = row.get("quantidade") or 0
            if row["tipo"] == "compra_bvg" and units > 0:
                count += units
                cost += abs(row["valor"])
            elif row["tipo"] == "venda_bvg":
                if not 0 < units <= count:
                    partial = True
                    continue
                basis = (cost * units + count // 2) // count
                realized += row["valor"] - basis
                count, cost = count - units, cost - basis
        if current or realized or partial:
            shares[ticker] = dict(q=current, value=current * asset["preco"], cost=cost,
                                  realized=realized, partial=partial or count != current)
    fixed = active_fixed(z, key, str(account["numero"]))
    fixed_total = sum(fixed_value(item, now) for item in fixed)
    coins = {ticker: {**position, "value": z["coins"][ticker]["preco"] * position["q"] // SCALE}
             for ticker, position in z["wallets"].get(key, {}).items() if ticker in z["coins"] and position["q"] > 0}
    price = sum(r["value"] for r in shares.values())
    partial = any(r["partial"] for r in shares.values())
    realized = sum(r["realized"] for r in shares.values() if not r["partial"])
    unrealized = sum(r["value"] - r["cost"] for r in shares.values() if not r["partial"])
    return dict(shares=shares, stocks=price, fixed=fixed, savings=fixed_total, coins=coins,
                crypto=sum(x["value"] for x in coins.values()), result=realized + unrealized + dividends,
                unrealized=unrealized, realized=realized, dividends=dividends, partial=partial)


def update_quotes(e, now, rng=RNG):
    z = markets(e)
    changed = False
    for is_asset, rows in ((True, e["ativos"]), (False, z["coins"])):
        for row in rows.values():
            if row.get("suspenso") or now - (row.get("ultima") or 0) < TICK:
                continue
            old = row["preco"]
            direction = 1 if rng.randrange(100) < 55 else -1
            bps = rng.randint(1, 35 if is_asset else min(120, max(5, row.get("vol") or 35))) * direction
            proposal = max(1, min(MAX_BALANCE, (old * (10_000 + bps) + 5000) // 10_000))
            if is_asset:
                recent = [dict(em=h["em"], preco=h["preco"]) for h in row.get("v43Quotes", [])
                          if 0 < h.get("preco", 0) <= MAX_BALANCE and h.get("em", now + 1) <= now]
                recent.sort(key=lambda x: x["em"])
                if not recent or recent[-1]["preco"] != old:
                    recent.append(dict(em=row.get("ultima") or now, preco=old))
                while len(recent) > 1 and recent[1]["em"] <= now - 6 * TICK:
                    recent.pop(0)
                lo = max(1, max((h["preco"] * 95 + 99) // 100 for h in recent))
                hi = min(MAX_BALANCE, min(h["preco"] * 105 // 100 for h in recent))
                proposal = max(lo, min(hi, proposal)) if lo <= hi else old
                row.update(v43Quotes=[*recent, dict(em=now, preco=proposal)], precoAnterior=old, variacaoEm=now)
                changed = True
            else:
                row.update(anterior=old, historico=[*row.get("historico", []), dict(em=now, preco=proposal)][-288:])
            row.update(preco=proposal, ultima=now)
    return changed
