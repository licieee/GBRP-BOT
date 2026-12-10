from dataclasses import dataclass
from datetime import datetime
from urllib.parse import unquote, urlsplit

GUILD_ID = 1517613922054701208
DEVELOPER_ID = 565556135722221589
RG_REVIEW_CHANNEL = 1571649921184956446
FUNCTIONAL_CHANNEL_ID = 1579010160423338095
DOCUMENT_PANEL_CHANNEL_ID = 1580073283049492572
PERMIT_FORUM_ID = 1530972670764777582
HIGH_COMMAND_ROLE = 1531391318914240664
RG_REVIEW_ROLE = 1580085792506904596
RG_DEADLINE = datetime.fromisoformat("2026-12-20T17:00:00-03:00")


@dataclass(frozen=True)
class DatabaseSettings:
    host: str
    port: int
    database: str
    user: str
    password: str

    @classmethod
    def from_url(cls, value: str) -> "DatabaseSettings":
        message = "Configure DATABASE_URL no formato mysql://usuário:senha@host:porta/banco."
        try:
            url = urlsplit(value)
            port = url.port if url.port is not None else 3306
            name = unquote(url.path[1:], errors="strict")
            if (
                url.scheme != "mysql"
                or not url.hostname
                or not url.username
                or not url.password
                or not name
                or "/" in name
                or not 1 <= port <= 65535
                or any(char in value for char in "<>?#")
                or any(char.isspace() for char in value)
                or url.netloc.count("@") != 1
            ):
                raise ValueError
            return cls(
                url.hostname, port, name, unquote(url.username, errors="strict"),
                unquote(url.password, errors="strict"),
            )
        except ValueError:
            raise ValueError(message) from None

STAFF_ROLES = frozenset({
    1531410607939649568, 1531410769223221289, 1517622790620975285,
    1530234859812032532, 1529614704891138129, 1529986893121454211,
    1570077425440923699, 1529987798470492160, 1530234582639841330,
})
SSU_CHANNEL = 1529610933620572181
VOTE_CHANNEL = 1529610694084006079
SSU_PING_ROLE = 1529664318591865042

ANNOUNCEMENT_ADMIN_LEVELS = {
    1517622790620975285: 5, 1530234859812032532: 5,
    1529614704891138129: 4, 1529986893121454211: 4,
    1570077425440923699: 3, 1529987798470492160: 3,
    1530234582639841330: 2,
}

RG_STAFF_ROLES = STAFF_ROLES | frozenset({
    1530234372370993355,  # Supervisor Aprendiz
    1518606544348909710,  # Gerente de Moderação
    1529658692004479127,  # Moderador
    1529614749082456104,  # Moderador Estagiário
    1570076982635667476,  # Moderador Teste
})
