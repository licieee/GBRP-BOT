"""Embeds for the /sessao panel and its public announcements."""

from datetime import datetime, timezone

from ..config import SSU_CHANNEL, SSU_PING_ROLE, VOTE_CHANNEL
from ..presentation import COMMUNITY, embed_card

LEGACY_FOOTER = f"{COMMUNITY} • Sessão de teste"
FOOTER = f"{COMMUNITY} • Sessão"
BALLOT_EMOJIS = ("1️⃣", "2️⃣", "3️⃣")
EMBED_VERSION = 3
VOTING_BLUE = 0x2878E0
OPEN_GREEN = 0x239C63
CLOSED_RED = 0xD64351
SESSION_COLOURS = {"online": OPEN_GREEN, "offline": CLOSED_RED}


def session_card(kind, *, section, title, description, logo=None, timestamp=None):
    return embed_card(
        section=section, title=title, description=description, colour=SESSION_COLOURS.get(kind, VOTING_BLUE),
        timestamp=timestamp, thumbnail=logo,
    ).set_footer(text=FOOTER)


def vote_count_label(count):
    return f"{count} voto" if count == 1 else f"{count} votos"


def panel_card(current, *, logo=None):
    status = current["avisos"].get("sessao", {}).get("tipo")
    ballot = current["avisos"].get("votacao", {}).get("tipo")
    card = session_card(
        status, section="Operações de sessão", title="📡 Central da equipe",
        description=f"> **Avisos da cidade**\n> O cargo <@&{SSU_PING_ROLE}> recebe uma notificação na abertura "
                    "da votação e da sessão. O encerramento é publicado sem menções.", logo=logo,
    )
    card.add_field(name="Situação da cidade", value={
        "online": "🟢 **Sessão aberta**", "offline": "🔴 **Sessão fechada**",
    }.get(status, "⚪ Aguardando o primeiro aviso"))
    if ballot == "votacao":
        total = len(current["votacao"]["votos"])
        vote_status = f"🔵 **Aberta** · {vote_count_label(total)}"
    else:
        vote_status = "Sem votação aberta"
    card.add_field(name="Votação de horário", value=vote_status)
    card.add_field(
        name="🗳️ Planejar a próxima sessão", inline=False,
        value=f"Em <#{VOTE_CHANNEL}>, publique três horários de Brasília e a previsão de temperatura. "
              "Use **Encerrar e apurar** para divulgar o resultado.",
    )
    card.add_field(
        name="📣 Publicar o status", inline=False,
        value=f"**Iniciar sessão** e **Fechar sessão** atualizam <#{SSU_CHANNEL}> e o canal de votação. "
              "Iniciar a sessão também remove a votação em andamento.",
    )
    return card


def poll_card(poll, *, opened, timestamp, logo=None):
    counts = [0, 0, 0]
    for index in poll["votos"].values():
        counts[index] += 1
    total = sum(counts)
    status = "🔵 **Votação aberta**" if opened else "🔒 **Votação encerrada**"
    description = f"> {status} · Horário de Brasília\n> **Clima previsto** · {poll['clima']}"
    description += f"\n\n📊 **{vote_count_label(total)} no total**"
    if opened:
        description += "\n-# Selecione um horário abaixo. Você pode mudar seu voto até a equipe encerrar a votação."
    card = session_card(
        "votacao", section="Agenda da cidade", timestamp=timestamp, logo=logo,
        title="🗳️ Escolha o horário da próxima sessão" if opened else "🏁 Resultado da votação de sessão",
        description=description,
    )
    for hour, emoji, count in zip(poll["horarios"], BALLOT_EMOJIS, counts):
        share = count / total if total else 0
        filled = round(share * 10)
        progress = "▰" * filled + "▱" * (10 - filled)
        card.add_field(name=f"{emoji}  {hour}", value=f"`{progress}`  **{share:.0%}** · {vote_count_label(count)}",
                       inline=False)
    if not opened:
        winners = [hour for hour, count in zip(poll["horarios"], counts) if count == max(counts)]
        if not total:
            result = "Nenhum voto registrado. A equipe vai definir o próximo horário."
        elif len(winners) == 1:
            result = f"🏆 **{winners[0]}** foi o horário mais votado."
        else:
            result = "⚖️ Empate entre **" + "** e **".join(winners) + "**. A equipe vai decidir o horário."
        card.add_field(name="Apuração", value=f"{result}\nAcompanhe a abertura em <#{SSU_CHANNEL}>.", inline=False)
    return card


def notice_card(current, destination, *, logo=None):
    notice = current["avisos"][destination]
    kind = notice["tipo"]
    timestamp = datetime.fromtimestamp(notice["versao"] / 1000, timezone.utc)
    if kind in {"votacao", "resultado"}:
        return poll_card(current["votacao"], opened=kind == "votacao", timestamp=timestamp, logo=logo)
    if kind == "cancelada":
        return session_card(
            kind, section="Agenda da cidade", title="🚫 Votação cancelada", timestamp=timestamp, logo=logo,
            description="> **Consulta encerrada pela equipe**\n\n"
                        f"Acompanhe este canal para participar da próxima votação. Os avisos de abertura saem em <#{SSU_CHANNEL}>.",
        )
    if kind == "online":
        card = session_card(
            kind, section="Comunicado de sessão", title="🟢 Sessão iniciada", timestamp=timestamp, logo=logo,
            description="> **Cidade online · Acesso liberado**\n\nA sessão está aberta. Prepare seu personagem e entre na cidade.",
        )
        card.add_field(name="🕒 Abertura", value=f"<t:{int(timestamp.timestamp())}:t>")
        if destination == "sessao":
            card.add_field(name="🔑 Código do servidor", value="`RPGB`")
            card.add_field(name="Pronto para entrar?",
                           value="No jogo, use o código acima para entrar no servidor privado.", inline=False)
        else:
            card.add_field(name="📣 Aviso e código de acesso", value=f"<#{SSU_CHANNEL}>")
        return card
    card = session_card(
        kind, section="Comunicado de sessão", title="🔴 Sessão encerrada" if destination == "sessao" else "🔴 Sessão offline",
        timestamp=timestamp, logo=logo,
        description="> **Cidade offline · Sessão finalizada**\n\n"
                    "Obrigado por jogar com a gente. A cidade está offline e teremos outra sessão em breve.",
    )
    card.add_field(name="🕒 Encerramento", value=f"<t:{int(timestamp.timestamp())}:t>")
    card.add_field(
        name="📌 Acompanhe a próxima sessão", value=(
            f"Horários em <#{VOTE_CHANNEL}>" if destination == "sessao" else f"Avisos de abertura em <#{SSU_CHANNEL}>"
        ),
    )
    return card


def action_card(action, *, synced, logo=None):
    title = {
        "votacao": "Votação aberta", "resultado": "Votação apurada", "cancelada": "Votação cancelada",
        "online": "Sessão iniciada", "offline": "Sessão encerrada",
    }[action]
    status_action = action in SESSION_COLOURS
    if synced:
        description = (f"Os avisos foram atualizados em <#{SSU_CHANNEL}> e <#{VOTE_CHANNEL}>."
                       if status_action else f"Confira o aviso em <#{VOTE_CHANNEL}>.")
    else:
        description = f"**Ação registrada** · {title}\nO bot vai retomar a publicação e a limpeza dos avisos pendentes."
    return session_card(
        action, section="Operações de sessão", logo=logo, timestamp=datetime.now(timezone.utc),
        title=title if synced else "⏳ Atualização pendente", description=description,
    )
