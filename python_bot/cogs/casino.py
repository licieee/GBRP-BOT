import logging
from collections import Counter
from datetime import datetime
from random import SystemRandom

import discord
from discord import app_commands
from discord.ext import commands, tasks

from ..presentation import embed_card
from .economy import (
    MAX_BALANCE, ZONE, Form, OwnedView, account_for, available, cents,
    economy, funds, ledger, locked,
)
from .rg import CharacterError, GUILD
from .rg_photo import timestamp
from .whitelist import respond

log = logging.getLogger(__name__)
RNG = SystemRandom()
GAMES = {"dice": "🎲 Dados", "cards": "🃏 Carta maior", "slots": "🎰 Caça-níquel",
         "roulette": "🎡 Roleta", "poker": "♠️ Poker de cinco cartas", "blackjack": "🃏 Blackjack"}
RED = {1, 3, 5, 7, 9, 12, 14, 16, 18, 19, 21, 23, 25, 27, 30, 32, 34, 36}
HAND_NAMES = ("Carta alta", "Um par", "Dois pares", "Trinca", "Sequência", "Flush", "Full house", "Quadra", "Straight flush")
SYMBOLS = ("🍒", "🍋", "🍀", "💎", "⭐")


def casino_state(state):
    casino = state.setdefault("cassinoRecreativo", {"aberto": True})
    casino.setdefault("jogadores", {})
    casino.setdefault("jogos", {})
    return casino


def deck():
    cards = [{"r": value, "s": suit} for suit in ("♠", "♥", "♣", "♦") for value in range(2, 15)]
    RNG.shuffle(cards)
    return cards


def cards_text(cards):
    return "  ".join(str({11: "J", 12: "Q", 13: "K", 14: "A"}.get(card["r"], card["r"])) + card["s"] for card in cards)


def poker_rank(cards):
    ranks = sorted((card["r"] for card in cards), reverse=True)
    counts = sorted(Counter(ranks).items(), key=lambda group: (group[1], group[0]), reverse=True)
    keys = tuple(value for value, _ in counts)
    flush = len({card["s"] for card in cards}) == 1
    straight = (5 if ranks == [14, 5, 4, 3, 2] else ranks[0]
                if len(set(ranks)) == 5 and ranks[0] - ranks[-1] == 4 else 0)
    if straight and flush:
        return (8, straight)
    if counts[0][1] == 4:
        return (7, *keys)
    if counts[0][1] == 3 and counts[1][1] == 2:
        return (6, *keys)
    if flush:
        return (5, *ranks)
    if straight:
        return (4, straight)
    if counts[0][1] == 3:
        return (3, *keys)
    if counts[0][1] == 2:
        return (2 if counts[1][1] == 2 else 1, *keys)
    return (0, *ranks)


def blackjack_value(cards):
    value = sum(11 if card["r"] == 14 else min(card["r"], 10) for card in cards)
    aces = sum(card["r"] == 14 for card in cards)
    return value - 10 * min(aces, max(0, (value - 12) // 10))


def payout(bet, player, house):
    return bet * 2 if player > house else bet if player == house else 0


def casino_result(kind, bet, selection):
    if kind == "dice":
        left, right = ([RNG.randint(1, 6), RNG.randint(1, 6)] for _ in range(2))
        return payout(bet, sum(left), sum(right)), f"Você: {left} = {sum(left)}\nCasa: {right} = {sum(right)}"
    if kind == "cards":
        left, right = deck()[:2]
        return payout(bet, left["r"], right["r"]), f"Você: {cards_text([left])}\nCasa: {cards_text([right])}"
    if kind == "slots":
        landed = [RNG.choice(SYMBOLS) for _ in range(3)]
        matches = len(set(landed))
        return bet * (5 if matches == 1 else 1 if matches == 2 else 0), "  ".join(landed)
    if kind == "roulette":
        number = RNG.randrange(37)
        colour = "verde" if number == 0 else "vermelho" if number in RED else "preto"
        gain = bet * 36 if selection == str(number) else bet * 2 if selection == colour and colour != "verde" else 0
        return gain, f"Escolha: {selection}\nResultado: {number} • {colour}"
    if kind == "poker":
        cards = deck()
        left, right = cards[:5], cards[5:10]
        a, b = poker_rank(left), poker_rank(right)
        return payout(bet, a, b), f"Você: {cards_text(left)} • {HAND_NAMES[a[0]]}\nCasa: {cards_text(right)} • {HAND_NAMES[b[0]]}"
    raise CharacterError("Jogo inválido.")


def finish(state, uid, hand, prize, detail):
    e = economy(state)
    player = casino_state(state)["jogadores"][uid]
    account = e["contas"].get(uid)
    if not account or account["numero"] != hand["conta"]:
        player.pop("mao", None)
        return {"cancelled": True}
    if account["saldo"] + prize > MAX_BALANCE:
        raise CharacterError("Resultado fora do limite contábil.")
    if prize:
        account["saldo"] += prize
        ledger(e, "cassino_retorno", uid, prize, jogo=hand["game"], rodada=hand["id"], conta=hand["conta"])
    row = dict(id=hand["id"], interaction=hand["interaction"], jogo=GAMES[hand["game"]], resultado=detail,
               entrada=hand["bet"], premio=prize, em=timestamp())
    player["partidas"] = player.get("partidas", 0) + 1
    player["vitorias"] = player.get("vitorias", 0) + int(prize > hand["bet"])
    player["resultado"] = player.get("resultado", 0) + prize - hand["bet"]
    player["historico"] = [*player.get("historico", []), row][-50:]
    player.pop("mao", None)
    return {**row, "saldo": account["saldo"]}


def settle_blackjack(state, uid, hand):
    left, right = hand["player"], hand["dealer"]
    a = blackjack_value(left)
    natural_player = len(left) == 2 and a == 21
    natural_dealer = len(right) == 2 and blackjack_value(right) == 21
    if not natural_player and not natural_dealer:
        while a <= 21 and blackjack_value(right) < 17 and hand["deck"]:
            right.append(hand["deck"].pop())
    b = blackjack_value(right)
    if natural_player or natural_dealer:
        player, house = natural_player, natural_dealer
    elif a > 21:
        player, house = 0, 1
    elif b > 21:
        player, house = 1, 0
    else:
        player, house = a, b
    return finish(state, uid, hand, payout(hand["bet"], player, house),
                  f"Você: {cards_text(left)} ({a})\nCasa: {cards_text(right)} ({b})")


def begin(state, uid, kind, bet, selection, interaction_id):
    if kind not in GAMES or not 1000 <= bet <= 50_000:
        raise CharacterError("Informe uma entrada entre R$ 10 e R$ 500.")
    if kind == "roulette" and selection not in {"vermelho", "preto", *(str(n) for n in range(37))}:
        raise CharacterError("Escolha vermelho, preto ou um número de 0 a 36.")
    now = timestamp()
    date = datetime.fromtimestamp(now / 1000, ZONE).date().isoformat()
    e = economy(state)
    account = account_for(e, uid)
    casino = casino_state(state)
    if not casino.get("aberto") or not casino["jogos"].get(kind, True):
        raise CharacterError("Jogo indisponível.")
    player = casino["jogadores"].setdefault(uid, {"historico": [], "partidas": 0})
    if player.get("mao") and player["mao"]["conta"] != account["numero"]:
        player.pop("mao")
    if player.get("mao"):
        raise CharacterError("Conclua a mão de blackjack antes de começar outra.")
    if any(item.get("interaction") == interaction_id for item in player["historico"]):
        raise CharacterError("Esta rodada já foi processada.")
    if date != player.get("dia"):
        player.update(dia=date, entradasDia=0, rodadasDia=0)
    if player.get("rodadasDia", 0) >= 20 or player.get("entradasDia", 0) + bet > 200_000:
        raise CharacterError("Limite diário atingido.")
    if now - player.get("ultima", 0) < 15_000:
        raise CharacterError("Aguarde o intervalo entre partidas.")
    if available(account) < bet or account["saldo"] + bet * 36 > MAX_BALANCE:
        raise CharacterError("Saldo indisponível ou fora do limite.")
    account["saldo"] -= bet
    player.update(ultima=now, entradasDia=player.get("entradasDia", 0) + bet, rodadasDia=player.get("rodadasDia", 0) + 1)
    row = ledger(e, "cassino_entrada", uid, -bet, jogo=kind, conta=account["numero"], interaction=interaction_id)
    hand = dict(id=row["id"], interaction=interaction_id, game=kind, bet=bet, conta=account["numero"], em=now)
    if kind == "blackjack":
        cards = deck()
        hand.update(deck=cards[4:], player=cards[:2], dealer=cards[2:4], rev=0, expira=now + 180_000)
        player["mao"] = hand
        if blackjack_value(hand["player"]) == 21 or blackjack_value(hand["dealer"]) == 21:
            return settle_blackjack(state, uid, hand)
        return {"hand": hand}
    prize, detail = casino_result(kind, bet, selection)
    return finish(state, uid, hand, prize, detail)


def blackjack_move(state, uid, round_id, rev, hit):
    player = casino_state(state)["jogadores"].get(uid, {})
    hand = player.get("mao")
    if not hand or hand["id"] != round_id or hand["rev"] != rev:
        raise CharacterError("Partida encerrada ou painel desatualizado.")
    account = economy(state)["contas"].get(uid)
    if not account or account["numero"] != hand["conta"]:
        player.pop("mao")
        return {"cancelled": True}
    if not hit or timestamp() >= hand["expira"] or locked(account) or not hand["deck"]:
        return settle_blackjack(state, uid, hand)
    hand["player"].append(hand["deck"].pop())
    hand["rev"] += 1
    if blackjack_value(hand["player"]) >= 21:
        return settle_blackjack(state, uid, hand)
    return {"hand": hand}


class Casino(commands.Cog):
    def __init__(self, bot, store):
        self.bot, self.store = bot, store

    async def cog_load(self):
        self.settle_expired.start()

    def cog_unload(self):
        self.settle_expired.cancel()

    async def result(self, interaction, uid, outcome):
        view = None
        if hand := outcome.get("hand"):
            card = embed_card(section="Banrisul RP", title="🃏 Blackjack", protocol=hand["id"], description=(
                f"**Sua mão:** {cards_text(hand['player'])} ({blackjack_value(hand['player'])})\n"
                f"**Casa:** {cards_text(hand['dealer'][:1])} 🂠"
            ))
            view = OwnedView(interaction.user.id)
            for name, hit in (("Comprar carta", True), ("Parar", False)):
                button = discord.ui.Button(label=name)
                async def move(i, taking=hit):
                    await i.response.defer()
                    try:
                        result = await self.store.update(lambda data: blackjack_move(data, uid, hand["id"], hand["rev"], taking))
                    except CharacterError as error:
                        return await respond(i, str(error))
                    await self.result(i, uid, result)
                button.callback = move
                view.add_item(button)
        elif outcome.get("cancelled"):
            card = embed_card(section="Banrisul RP", title="Partida encerrada", description="A conta original foi removida.")
        else:
            card = embed_card(section="Banrisul RP", title=outcome["jogo"], description=outcome["resultado"], protocol=outcome["id"])
            for label, amount in (("Entrada", outcome["entrada"]), ("Retorno", outcome["premio"]), ("Saldo", outcome["saldo"])):
                card.add_field(name=label, value=funds(amount))
        await interaction.edit_original_response(embed=card, view=view)

    @app_commands.guilds(GUILD)
    @app_commands.command(name="cassino", description="Central de entretenimento do servidor")
    async def panel(self, interaction: discord.Interaction):
        uid = str(interaction.user.id)
        state = await self.store.read()
        account = economy(state)["contas"].get(uid)
        casino = casino_state(state)
        player = casino["jogadores"].get(uid, {})
        card = embed_card(section="Banrisul RP", title="🎰 Royal Casino Gramado", description=(
            "Entretenimento com créditos internos do RP. Entrada de R$ 10 a R$ 500 por rodada. "
            "Limite diário de 20 partidas e R$ 2.000 em entradas."
        ), colour=0xE7AA42)
        card.add_field(name="Situação", value="Aberto" if casino["aberto"] else "Fechado")
        card.add_field(name="Saldo", value=funds(available(account)) if account else "Sem conta")
        card.add_field(name="Partidas", value=str(player.get("partidas", 0)))
        view = OwnedView(interaction.user.id)
        if hand := player.get("mao"):
            resume = discord.ui.Button(label="Continuar blackjack")
            async def resume_hand(i):
                await i.response.defer()
                latest = casino_state(await self.store.read())["jogadores"].get(uid, {}).get("mao")
                if not latest:
                    return await respond(i, "Partida já encerrada.")
                await self.result(i, uid, {"hand": latest})
            resume.callback = resume_hand
            view.add_item(resume)
        elif account and casino["aberto"] and not locked(account):
            for kind, label in GAMES.items():
                if not casino["jogos"].get(kind, True):
                    continue
                control = discord.ui.Button(label=label)
                async def wager(i, game=kind):
                    async def play(j, fields):
                        bet = cents(fields["valor"])
                        value = fields.get("escolha", "").casefold()
                        result = await self.store.update(lambda data: begin(data, uid, game, bet, value, str(j.id)))
                        await self.result(j, uid, result)
                    fields = [("valor", "Entrada em créditos RP", 25, 1)]
                    if game == "roulette":
                        fields.append(("escolha", "Vermelho, preto ou número 0 a 36", 15, 1))
                    await i.response.send_modal(Form(GAMES[game], fields, play))
                control.callback = wager
                view.add_item(control)
        history = discord.ui.Button(label="Histórico")
        async def show_history(i):
            latest = casino_state(await self.store.read())["jogadores"].get(uid, {})
            lines = [
                f"**{row.get('jogo', 'Partida')}** • {row.get('resultado', '—')}\n"
                f"Entrada: {funds(row.get('entrada') or 0)} • Retorno: {funds(row.get('premio') or 0)}"
                for row in reversed(latest.get("historico", [])[-8:])
            ]
            await i.response.send_message(embed=embed_card(
                section="Banrisul RP", title="Histórico do cassino", description="\n\n".join(lines) or "Nenhuma partida.",
            ), ephemeral=True)
        history.callback = show_history
        view.add_item(history)
        await interaction.response.send_message(embed=card, view=view, ephemeral=True)

    @tasks.loop(seconds=30)
    async def settle_expired(self):
        state = await self.store.read()
        for uid, player in casino_state(state)["jogadores"].items():
            hand = player.get("mao")
            if not hand or hand["expira"] > timestamp():
                continue
            try:
                await self.store.update(lambda data: blackjack_move(data, uid, hand["id"], hand["rev"], False))
            except CharacterError as error:
                log.warning("Blackjack pendente para %s: %s", uid, error)

    @settle_expired.before_loop
    async def wait_for_discord(self):
        await self.bot.wait_until_ready()
