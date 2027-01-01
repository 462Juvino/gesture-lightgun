"""📱 Celular pistola (v0.19): o celular vira a pistola, sem câmera.

Como funciona (tudo grátis, sem Firebase — o caminho
controleCelular do RTDB está bloqueado por regra, 401):

1. O programa gera uma sala descartável (código de 8 letras) e
   sobe um servidor HTTP só em 127.0.0.1 com a página HOST.
2. O navegador do PC abre essa página: ela mostra o QR/código e
   entra no PeerJS cloud (sinalização gratuita) com o id da sala.
3. O celular escaneia o QR e abre controle-celular.html?sala=CODIGO
   (página hospedada no RDM/GitHub Pages, HTTPS p/ o giroscópio
   liberar). Ele conecta direto no host via WebRTC (PeerJS):
   giroscópio = mira absoluta, toque = tiro, botão = recarga.
4. A página host repassa cada evento pro programa por POST em
   localhost (com token da sessão). O programa move o mouse
   absoluto e clica como sempre — Duck Hunt nem sabe a diferença.

Mesma rede ou internet: a sinalização é na nuvem do PeerJS e os
dados vão ponto a ponto (STUN). Sem TURN (pago), redes muito
fechadas (NAT simétrico dos dois lados) podem não conectar — a
página diz o erro, nada finge que conectou. Sala nova a cada
abertura; feche o programa e a sala morre.
"""
from __future__ import annotations

import json
import math
import queue
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, urlparse

# Sem 0/O/1/I/L: código legível pra digitar se o QR falhar.
ROOM_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
ROOM_LEN = 8
PEER_PREFIX = "mao-na-mira-"
PEERJS_CDN = ("https://cdnjs.cloudflare.com/ajax/libs/peerjs/"
              "1.5.5/peerjs.min.js")
DEFAULT_PHONE_URL = "https://462juvino.github.io/controle-celular.html"
EVENT_TYPES = ("aim", "shoot", "reload", "calibrate", "start",
               "coin", "connected", "disconnected", "host_ready",
               "host_error")


def generate_room_code(rng=None) -> str:
    """Código de sala descartável (8 chars, ~8,5e11 combinações)."""
    if rng is not None:
        return "".join(ROOM_ALPHABET[int(rng() * len(ROOM_ALPHABET))
                                     % len(ROOM_ALPHABET)]
                       for _ in range(ROOM_LEN))
    return "".join(secrets.choice(ROOM_ALPHABET)
                   for _ in range(ROOM_LEN))


def normalize_room(code: str) -> str:
    return "".join(c for c in str(code).upper()
                   if c in ROOM_ALPHABET)[:ROOM_LEN]


def peer_id_for_room(room: str) -> str:
    """Id do host no PeerJS cloud (o celular deriva o mesmo)."""
    return PEER_PREFIX + normalize_room(room).lower()


def phone_url(base_url: str, room: str) -> str:
    sep = "&" if "?" in base_url else "?"
    return f"{base_url}{sep}sala={quote(normalize_room(room))}"


def qr_image_url(url: str, size: int = 260) -> str:
    """QR por API pública gratuita (mesmo padrão do camera-core).

    A URL com o código descartável da sala vai pra api.qrserver.com
    gerar a imagem; quem não quiser, digita o código na página."""
    return ("https://api.qrserver.com/v1/create-qr-code/?size="
            f"{size}x{size}&margin=10&data={quote(url, safe='')}")


def wrap180(deg: float) -> float:
    return ((deg + 180.0) % 360.0 + 360.0) % 360.0 - 180.0


class PhoneAimMapper:
    """Giroscópio (alpha/beta) -> mira absoluta 0..1.

    O primeiro dado (ou o próximo depois de calibrate()) vira o
    CENTRO: aponte pro meio da TV e calibre. Girar o celular pra
    direita diminui o alpha (x sobe com -dx); levantar a ponta
    aumenta o beta (y da tela desce com -dy) — mesmos sinais do
    PhoneController do camera-core.js. range_deg = graus de giro
    pra atravessar a tela inteira (menor = mais sensível)."""

    def __init__(self, range_deg: float = 50.0,
                 invert_x: bool = False, invert_y: bool = False):
        if not (5.0 <= float(range_deg) <= 180.0):
            raise ValueError(
                f"phone_range_deg fora do razoável: {range_deg!r}")
        self.range_deg = float(range_deg)
        self.invert_x = bool(invert_x)
        self.invert_y = bool(invert_y)
        self._center: tuple[float, float] | None = None
        self.pointer = (0.5, 0.5)

    @property
    def calibrated(self) -> bool:
        return self._center is not None

    def calibrate(self) -> None:
        """Próximo dado do giroscópio vira o centro da tela."""
        self._center = None

    def update(self, alpha: float, beta: float) -> tuple[float, float]:
        if self._center is None:
            self._center = (float(alpha), float(beta))
        dx = wrap180(float(alpha) - self._center[0])
        dy = float(beta) - self._center[1]
        x = 0.5 + (dx if self.invert_x else -dx) / self.range_deg
        y = 0.5 + (dy if self.invert_y else -dy) / self.range_deg
        self.pointer = (min(max(x, 0.0), 1.0),
                        min(max(y, 0.0), 1.0))
        return self.pointer


def parse_event(raw) -> dict | None:
    """Valida um evento vindo do celular/host. None = lixo, ignora.

    Só tipos conhecidos e números finitos passam: quem tem o
    código da sala controla a mira, mas não injeta outra coisa."""
    if not isinstance(raw, dict):
        return None
    kind = raw.get("type")
    if kind not in EVENT_TYPES:
        return None
    event = {"type": kind}
    if kind == "aim":
        for field_name in ("alpha", "beta", "gamma"):
            value = raw.get(field_name)
            if isinstance(value, bool) or \
                    not isinstance(value, (int, float)) or \
                    not math.isfinite(value):
                if field_name == "gamma":
                    event[field_name] = 0.0
                    continue
                return None
            event[field_name] = float(value)
    if kind == "host_error":
        event["message"] = str(raw.get("message", ""))[:200]
    return event


def host_page_html(room: str, base_url: str, token: str) -> str:
    """Página host servida em localhost: QR + PeerJS -> programa."""
    room = normalize_room(room)
    url = phone_url(base_url, room)
    data = json.dumps({
        "room": room,
        "peerId": peer_id_for_room(room),
        "phoneUrl": url,
        "token": token,
    })
    return """<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="dark">
<title>Mão na Mira — celular pistola</title>
<script src="__CDN__"></script>
<style>
  * { box-sizing: border-box; }
  body { margin:0; min-height:100vh; display:flex; flex-direction:column;
    align-items:center; justify-content:center; gap:14px; padding:24px;
    font-family: system-ui, -apple-system, "Segoe UI", sans-serif;
    background: radial-gradient(120% 120% at 50% 0%, #16263f, #0a1220);
    color:#f4f7fb; text-align:center; }
  h1 { margin:0; font-size:30px; }
  .sub { color:#7dd3fc; font-size:16px; margin:0; }
  .card { background:#101c30; border:1px solid #2a3a5c; border-radius:20px;
    padding:20px 26px; box-shadow:0 18px 40px rgba(0,0,0,.45); }
  #qr { width:260px; height:260px; border-radius:12px; background:#fff; }
  .sala { font-size:34px; font-weight:900; letter-spacing:.28em;
    color:#ffd23e; margin:10px 0 2px; }
  .url { color:#9fb6d8; font-size:13.5px; word-break:break-all;
    max-width:420px; }
  #status { font-size:17px; font-weight:700; min-height:24px; }
  #status.ok { color:#4ade80; } #status.erro { color:#ffb3ab; }
  .passos { color:#bcd6ee; font-size:15px; line-height:1.55;
    max-width:520px; margin:0; }
  .aviso { color:#7fa3c4; font-size:13px; max-width:520px; margin:0; }
</style>
</head>
<body>
  <h1>📱 Celular pistola</h1>
  <p class="sub">Escaneia o QR com o celular e ele vira a pistola.</p>
  <div class="card">
    <img id="qr" alt="QR pra abrir o controle no celular">
    <div class="sala" id="sala"></div>
    <div class="url" id="url"></div>
  </div>
  <div id="status">Abrindo a sala…</div>
  <p class="passos">No celular: <b>Ativar sensor</b> → aponta pro
    <b>meio da TV</b> → <b>Calibrar centro</b>. Mexer o celular mira,
    tocar no botão vermelho atira, o botão azul recarrega.<br>
    Depois clique na janela do <b>jogo</b> (RetroBat/Duck Hunt).</p>
  <p class="aviso">Não feche esta página enquanto joga (pode deixar
    atrás do jogo). A sala é descartável: fechou o Mão na Mira,
    o código morre. Sem QR, abra o endereço acima no celular e
    digite o código.</p>
<script>
"use strict";
var CFG = __DATA__;
var $ = function (id) { return document.getElementById(id); };
$("sala").textContent = CFG.room;
$("url").textContent = CFG.phoneUrl;
$("qr").src = "https://api.qrserver.com/v1/create-qr-code/?size=260x260" +
  "&margin=10&data=" + encodeURIComponent(CFG.phoneUrl);
function status(msg, cls) {
  var el = $("status"); el.textContent = msg; el.className = cls || "";
}
function toProgram(ev) {
  fetch("/evento?t=" + encodeURIComponent(CFG.token), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(ev),
    keepalive: true
  }).catch(function () {});
}
if (typeof Peer === "undefined") {
  status("Não carregou o PeerJS (sem internet no PC?). " +
    "Confira a conexão e recarregue esta página.", "erro");
  toProgram({ type: "host_error",
    message: "PeerJS nao carregou na pagina host (sem internet?)" });
} else {
  var peer = new Peer(CFG.peerId, { debug: 0 });
  var active = null;
  peer.on("open", function () {
    status("Sala aberta. Aguardando o celular…");
    toProgram({ type: "host_ready" });
  });
  peer.on("connection", function (conn) {
    if (active && active.open) { conn.close(); return; }
    active = conn;
    conn.on("open", function () {
      status("📱 Celular conectado! Calibra o centro e joga.", "ok");
      toProgram({ type: "connected" });
    });
    conn.on("data", function (data) {
      if (data && typeof data === "object") toProgram(data);
    });
    function caiu() {
      if (active === conn) active = null;
      status("Celular desconectou. Aguardando de novo…");
      toProgram({ type: "disconnected" });
    }
    conn.on("close", caiu);
    conn.on("error", caiu);
  });
  peer.on("error", function (err) {
    var msg = err && err.type ? err.type : String(err);
    if (msg === "unavailable-id")
      status("Esta sala já está em uso. Aperte N na janela do " +
        "Mão na Mira pra gerar outra sala.", "erro");
    else if (msg === "network" || msg === "server-error" ||
             msg === "socket-error" || msg === "socket-closed")
      status("Sem contato com o servidor do PeerJS (internet?). " +
        "Recarregue esta página.", "erro");
    else
      status("Erro de conexão: " + msg, "erro");
    toProgram({ type: "host_error", message: msg });
  });
  peer.on("disconnected", function () {
    /* Sinalização caiu, mas o canal com o celular pode seguir. */
    try { peer.reconnect(); } catch (e) {}
  });
}
</script>
</body>
</html>
""".replace("__CDN__", PEERJS_CDN).replace("__DATA__", data)


class PhoneGunServer:
    """Servidor local da página host + fila de eventos do celular.

    Escuta só em 127.0.0.1, porta livre do sistema. POST /evento
    exige o token da sessão (só a página host conhece): um site
    qualquer aberto no navegador não injeta tiro no localhost."""

    def __init__(self, base_url: str = DEFAULT_PHONE_URL,
                 room: str | None = None):
        self.base_url = base_url or DEFAULT_PHONE_URL
        self.room = normalize_room(room) if room else \
            generate_room_code()
        self.token = secrets.token_urlsafe(24)
        self.events: queue.Queue = queue.Queue()
        self._httpd: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    @property
    def peer_id(self) -> str:
        return peer_id_for_room(self.room)

    @property
    def phone_url(self) -> str:
        return phone_url(self.base_url, self.room)

    @property
    def host_url(self) -> str:
        port = self._httpd.server_address[1] if self._httpd else 0
        return f"http://127.0.0.1:{port}/"

    def start(self) -> str:
        """Sobe o servidor; devolve a URL local da página host."""
        server = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_args):  # sem spam no console
                pass

            def _send(self, code, body, content_type):
                payload = body.encode("utf-8") \
                    if isinstance(body, str) else body
                self.send_response(code)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(payload)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(payload)

            def do_GET(self):
                path = urlparse(self.path).path
                if path in ("/", "/host", "/index.html"):
                    self._send(200, host_page_html(
                        server.room, server.base_url, server.token),
                        "text/html; charset=utf-8")
                elif path == "/estado":
                    self._send(200, json.dumps(
                        {"sala": server.room,
                         "peer": server.peer_id}),
                        "application/json")
                else:
                    self._send(404, "nao encontrado", "text/plain")

            def do_POST(self):
                parsed = urlparse(self.path)
                if parsed.path != "/evento":
                    self._send(404, "nao encontrado", "text/plain")
                    return
                token = parse_qs(parsed.query).get("t", [""])[0]
                if not secrets.compare_digest(token, server.token):
                    self._send(403, "token invalido", "text/plain")
                    return
                try:
                    length = min(int(self.headers.get(
                        "Content-Length") or 0), 65536)
                    raw = json.loads(
                        self.rfile.read(length).decode("utf-8"))
                except (ValueError, UnicodeDecodeError):
                    self._send(400, "json invalido", "text/plain")
                    return
                event = parse_event(raw)
                if event is None:
                    self._send(400, "evento invalido", "text/plain")
                    return
                server.events.put(event)
                self._send(200, "ok", "text/plain")

        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._thread = threading.Thread(
            target=self._httpd.serve_forever, daemon=True,
            name="celular-pistola-host")
        self._thread.start()
        return self.host_url

    def drain(self) -> list[dict]:
        """Eventos pendentes, na ordem (mira velha é descartável:
        quem chama usa só a última mira do lote)."""
        out = []
        while True:
            try:
                out.append(self.events.get_nowait())
            except queue.Empty:
                return out

    def stop(self) -> None:
        if self._httpd is not None:
            self._httpd.shutdown()
            self._httpd.server_close()
            self._httpd = None


class PhoneGunSession:
    """Eventos do celular -> mouse absoluto/clique/tecla.

    Separado do laço da janela pra testar sem hardware: `out` é a
    saída de sempre (move/click/key). Tiro/recarga movem a mira
    pro último ponto antes de clicar, igual ao gesto da mão."""

    def __init__(self, range_deg: float = 50.0,
                 invert_x: bool = False, invert_y: bool = False,
                 shoot_cooldown_s: float = 0.18,
                 start_key: str = "1", coin_key: str = "5",
                 smoother=None):
        self.mapper = PhoneAimMapper(range_deg, invert_x, invert_y)
        self.smoother = smoother
        self.shoot_cooldown_s = float(shoot_cooldown_s)
        self.start_key = start_key
        self.coin_key = coin_key
        self.connected = False
        self.host_ready = False
        self.aim: tuple[float, float] | None = None
        self.last_aim_at = 0.0
        self.last_shot_at = -1e9
        self.status = "abrindo a sala no navegador..."

    def calibrate(self) -> None:
        self.mapper.calibrate()
        if self.smoother is not None:
            self.smoother.reset()
        self.status = ("centro recalibrando: aponte pro meio da TV "
                       "e segure um instante")

    def handle(self, event: dict, out, now: float) -> str:
        """Aplica um evento já validado; devolve o estado p/ tela."""
        kind = event.get("type")
        if kind == "host_ready":
            self.host_ready = True
            if not self.connected:
                self.status = "sala aberta: escaneie o QR no celular"
        elif kind == "host_error":
            self.status = ("erro na página host: "
                           + str(event.get("message") or "conexão")
                           + " (veja a página do QR)")
        elif kind == "connected":
            self.connected = True
            self.calibrate()
            self.status = ("celular conectado: aponte pro meio da "
                           "TV e calibre o centro")
        elif kind == "disconnected":
            self.connected = False
            self.status = "celular desconectou: aguardando de novo"
        elif kind == "aim":
            x, y = self.mapper.update(event["alpha"], event["beta"])
            if self.smoother is not None:
                x, y = self.smoother.update(x, y, now)
            self.aim = (x, y)
            self.last_aim_at = now
            out.move(x, y)
            if self.connected:
                self.status = "mirando com o celular"
        elif kind == "shoot":
            if now - self.last_shot_at >= self.shoot_cooldown_s:
                if self.aim is not None:
                    out.move(*self.aim)
                out.click("left")
                self.last_shot_at = now
                self.status = "tiro do celular"
        elif kind == "reload":
            if self.aim is not None:
                out.move(*self.aim)
            out.click("right")
            self.status = "recarga do celular"
        elif kind == "calibrate":
            self.calibrate()
        elif kind == "start":
            out.key(self.start_key)
            self.status = "start do celular"
        elif kind == "coin":
            out.key(self.coin_key)
            self.status = "coin do celular"
        return self.status
