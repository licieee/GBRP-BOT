"""Centavo and fractional-unit accounting for Banrisul investments."""

import re
from collections import defaultdict
from math import floor, log, log1p
from random import SystemRandom

from .economy import MAX_BALANCE, account_for, available, bank_history, credit, debit, identifier, ledger, locked
from .rg import CharacterError
from .rg_photo import eligible, owner_and_slot, timestamp

DAY = 86_400_000
WEEK = 7 * DAY
TICK = 300_000
SCALE = 1_000_000
PRODUCTS = {"POUP": ("Poupança", 30), "CDB": ("CDB", 50), "LCI": ("LCI", 40),
            "LCA": ("LCA", 40), "TES": ("Tesouro Municipal", 60)}
TERMS = (7, 15, 30, 60, 90)
ORDER_TERMS = {"1D": DAY, "7D": WEEK, "ATC": None}
CRYPTO_ANCHORS = {"BTC": 57_855_000, "ETH": 2_063_600, "SOL": 117_200, "USDR": 619}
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
    if len(active_fixed(z, key, number)) >= 40:
        raise CharacterError("Limite de 40 aplicações ativas.")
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


def reserved_shares(e, key, number, ticker):
    return sum(o["resto"] for o in e["ordens"].values()
               if o.get("status") == "aberta" and str(o.get("uid")) == key
               and str(o.get("conta", number)) == number and o.get("ticker") == ticker and o.get("lado") == "venda")


def place_order(e, key, number, ticker, side, units, limit, term, now):
    account = account_for(e, key, number)
    asset = e["ativos"].get(ticker)
    if not asset or asset.get("suspenso") or locked(account):
        raise CharacterError("Conta ou ativo indisponível para ordens.")
    if side not in {"compra", "venda"} or term not in ORDER_TERMS:
        raise CharacterError("Ordem inválida. Use validade 1D, 7D ou ATC.")
    integer(units, 1, 10_000_000)
    reserve = integer(units * integer(limit, 1, MAX_BALANCE), 1, MAX_BALANCE)
    if side == "compra":
        if reserve > available(account):
            raise CharacterError("Saldo disponível insuficiente para a reserva.")
        account["reservado"] = account.get("reservado", 0) + reserve
    elif units > asset.get("holders", {}).get(key, 0) - reserved_shares(e, key, number, ticker):
        raise CharacterError("Quantidade de ações livres insuficiente.")
    code = identifier("ORD")
    duration = ORDER_TERMS[term]
    e["ordens"][code] = dict(id=code, uid=key, conta=number, ticker=ticker, lado=side, preco=limit,
                            quantidade=units, resto=units, status="aberta", prazo=term, criado=now,
                            expira=now + duration if duration else None, ordemPython=True)
    return ledger(e, "ordem_aberta", key, 0, conta=number, ordem=code, ticker=ticker,
                  quantidade=units, preco=limit, reservado=reserve if side == "compra" else 0)


def order_account(state, e, order):
    account = e["contas"].get(order["uid"])
    rg = state.get("rgs", {}).get(order["uid"])
    if (account is not None and not locked(account) and str(account["numero"]) == order["conta"]
            and eligible(rg) and str(rg.get("numero")) == str(account.get("rg"))):
        return account
    return None


def fill_orders(e, asset, buy, sell, accounts, units, price):
    buyer = accounts[buy["uid"]] if buy else None
    seller = accounts[sell["uid"]] if sell else None
    cost = units * price
    cash = asset.get("caixaMercado", 0)
    if buy:
        reserved = units * buy["preco"]
        held_cash = buyer.get("reservado", 0)
        if reserved > held_cash or cost > buyer["saldo"] - buyer.get("bloqueado", 0) - held_cash + reserved:
            return []
    if sell and (units > asset["holders"].get(sell["uid"], 0) or seller["saldo"] + cost > MAX_BALANCE):
        return []
    if not sell and (units > asset_inventory(asset) or cash + cost > MAX_BALANCE):
        return []
    if not buy and cost > cash:
        return []
    receipts = []
    holders = asset["holders"]
    if buy:
        buyer["reservado"] -= reserved
        debit(buyer, cost)
        holders[buy["uid"]] = holders.get(buy["uid"], 0) + units
        receipts.append(ledger(e, "compra_bvg", buy["uid"], -cost, conta=buy["conta"],
                               ticker=buy["ticker"], quantidade=units, preco=price, ordem=buy["id"]))
    else:
        asset["sistema"] = asset.get("sistema", 0) + units
        asset["caixaMercado"] = cash - cost
    if sell:
        credit(seller, cost)
        holders[sell["uid"]] -= units
        receipts.append(ledger(e, "venda_bvg", sell["uid"], cost, conta=sell["conta"],
                               ticker=sell["ticker"], quantidade=units, preco=price, ordem=sell["id"]))
    else:
        asset["sistema"] -= units
        asset["caixaMercado"] = cash + cost
    for order in (buy, sell):
        if order:
            order["resto"] -= units
            if not order["resto"]:
                order["status"] = "executada"
    return receipts


def match_orders(state, e):
    by_asset = defaultdict(list)
    accounts = {}
    for order in e["ordens"].values():
        if not (order.get("ordemPython") and order["status"] == "aberta" and order["resto"] > 0):
            continue
        account = order_account(state, e, order)
        if account is not None:
            accounts[order["uid"]] = account
            by_asset[order["ticker"]].append(order)
    receipts = []
    for ticker, orders in by_asset.items():
        asset = e["ativos"].get(ticker)
        if not asset or asset.get("suspenso"):
            continue
        buys = sorted((o for o in orders if o["lado"] == "compra"), key=lambda o: (-o["preco"], o["criado"], o["id"]))
        sells = sorted((o for o in orders if o["lado"] == "venda"), key=lambda o: (o["preco"], o["criado"], o["id"]))
        for buy in buys:
            for sell in sells:
                if not buy["resto"] or sell["preco"] > buy["preco"]:
                    break
                if not sell["resto"] or owner_and_slot(buy["uid"])[0] == owner_and_slot(sell["uid"])[0]:
                    continue
                maker = min((buy, sell), key=lambda o: (o["criado"], o["id"]))
                price = maker["preco"]
                room = (MAX_BALANCE - accounts[sell["uid"]]["saldo"]) // price
                units = min(buy["resto"], sell["resto"], room)
                if units:
                    receipts.extend(fill_orders(e, asset, buy, sell, accounts, units, price))
        price = asset["preco"]
        for buy in buys:
            if buy["preco"] >= price:
                room = (MAX_BALANCE - asset.get("caixaMercado", 0)) // price
                units = min(buy["resto"], asset_inventory(asset), room)
                if units:
                    receipts.extend(fill_orders(e, asset, buy, None, accounts, units, price))
        for sell in sells:
            if sell["preco"] <= price:
                room = (MAX_BALANCE - accounts[sell["uid"]]["saldo"]) // price
                units = min(sell["resto"], asset.get("caixaMercado", 0) // price, room)
                if units:
                    receipts.extend(fill_orders(e, asset, None, sell, accounts, units, price))
    return receipts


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
        reserved = reserved_shares(e, key, number, ticker)
        if units > held - reserved or total > cash:
            raise CharacterError("Quantidade livre ou caixa de recompra insuficiente. Confira suas ordens abertas.")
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
    fee_key = "transferFee" if operation == "transferencia" else "fee"
    if not coin or coin.get("suspenso") or coin["preco"] != quote or z.get(fee_key, 0) != bps:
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
            if owner_and_slot(dest)[0] == owner_and_slot(key)[0] or locked(receiver):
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
    fixed_profit = fixed_total - sum(item["valor"] for item in fixed)
    fixed_realized = sum(row.get("rendimento") or 0 for row in history if row["tipo"] == "aplicacao_resgate")
    crypto_realized = sum(row.get("resultado") or 0 for row in history if row["tipo"] == "cripto_venda")
    crypto_unrealized = sum(row["value"] - row["cost"] for row in coins.values())
    price = sum(r["value"] for r in shares.values())
    partial = any(r["partial"] for r in shares.values())
    realized = sum(r["realized"] for r in shares.values() if not r["partial"])
    unrealized = sum(r["value"] - r["cost"] for r in shares.values() if not r["partial"])
    return dict(shares=shares, stocks=price, fixed=fixed, savings=fixed_total, coins=coins,
                crypto=sum(x["value"] for x in coins.values()), result=realized + unrealized + dividends,
                unrealized=unrealized, realized=realized, dividends=dividends, partial=partial,
                fixed_profit=fixed_profit, fixed_realized=fixed_realized,
                crypto_realized=crypto_realized, crypto_unrealized=crypto_unrealized)


def market_move(price, anchor, up_chance, max_bps, flow, rng):
    roll = rng.randrange(100)
    if roll >= 95:
        return 0
    sign = 1 if roll < up_chance else -1
    magnitude = rng.randint(1, max(1, max_bps // 4)) * (4 if rng.randrange(100) < 8 else 1)
    correction = min(max_bps / 2, max(-max_bps / 2, -log(price / anchor) * max_bps * 0.6))
    bias = correction + min(max_bps / 4, max(-max_bps / 4, flow))
    drift = sign * magnitude * min(1.8, max(0.15, 1 + sign * bias / max_bps * 2))
    return min(max_bps, max(-max_bps, drift))


def update_quotes(e, now, rng=RNG):
    z = markets(e)
    changed = False
    flow = defaultdict(int)
    if any(not row.get("suspenso") and now - (row.get("ultima") or 0) >= TICK for row in e["ativos"].values()):
        for tx in e.get("movimentos", ()):
            if (tx.get("em") or 0) >= now - TICK and tx.get("tipo") in {"compra_bvg", "venda_bvg"}:
                flow[tx.get("ticker")] += (1 if tx["tipo"] == "compra_bvg" else -1) * (tx.get("quantidade") or 0)
    for is_asset, rows in ((True, e["ativos"]), (False, z["coins"])):
        for ticker, row in rows.items():
            if row.get("suspenso") or now - (row.get("ultima") or 0) < TICK:
                continue
            old = row["preco"]
            anchor = row.get("v43Anchor")
            if type(anchor) is not int or anchor < 1:
                anchor = old if is_asset else CRYPTO_ANCHORS.get(ticker, old)
                row["v43Anchor"] = anchor
            volume = flow[ticker] if is_asset else 0
            pressure = (1 if volume > 0 else -1) * min(6, log1p(abs(volume)))
            limit = 35 if is_asset else max(2, min(140, floor((row.get("vol") or 100) / 6 + 0.5)))
            bps = market_move(old, anchor, 55 if is_asset else 57, limit, pressure, rng)
            cap = MAX_BALANCE if is_asset else max(old, 10**12)
            proposal = max(1, min(cap, floor(old * (1 + bps / 10_000) + 0.5))) if bps else old
            if is_asset:
                recent = [dict(em=h["em"], preco=h["preco"]) for h in row.get("v43Quotes", [])
                          if 0 < h.get("preco", 0) <= MAX_BALANCE and h.get("em", now + 1) <= now]
                recent.sort(key=lambda x: x["em"])
                if not recent or recent[-1]["preco"] != old:
                    recent.append(dict(em=min(now, row.get("ultima") or now), preco=old))
                while len(recent) > 1 and recent[1]["em"] <= now - 6 * TICK:
                    recent.pop(0)
                lo = max(1, max((h["preco"] * 95 + 99) // 100 for h in recent))
                hi = min(MAX_BALANCE, min(h["preco"] * 105 // 100 for h in recent))
                proposal = max(lo, min(hi, proposal)) if lo <= hi else old
                row.update(v43Quotes=[*recent, dict(em=now, preco=proposal)][-16:], precoAnterior=old, variacaoEm=now)
                changed = True
            else:
                history = [*row.get("historico", []), dict(em=now, preco=proposal)]
                if len(history) > 14_400:
                    recent = [x for x in history if x["em"] >= now - 30 * DAY]
                    older = {x["em"] // (3 * TICK): x for x in history if now - 90 * DAY <= x["em"] < now - 30 * DAY}
                    history = [*older.values(), *recent][-14_400:]
                row.update(anterior=old, historico=history)
            row.update(preco=proposal, ultima=now)
    return changed
