"""📱 Celular pistola (v0.19): sala/QR, mira do giroscópio,
eventos validados, servidor local da página host e sessão que
vira mouse/clique. Sem hardware: o teste real é no celular."""
import json
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from gesture_lightgun.cli import build_parser
from gesture_lightgun.config import Config
from gesture_lightgun.phone_gun import (
    PEERJS_CDN, ROOM_ALPHABET, PhoneAimMapper, PhoneGunServer,
    PhoneGunSession, generate_room_code, host_page_html,
    normalize_room, parse_event, peer_id_for_room, phone_url,
    qr_image_url, wrap180)
from gesture_lightgun.setup_ui import aim_note_text, players_note_text


class FakeOut:
    def __init__(self):
        self.moves = []
        self.clicks = []
        self.keys = []

    def move(self, x, y):
        self.moves.append((x, y))

    def click(self, button="left"):
        self.clicks.append(button)

    def key(self, key):
        self.keys.append(key)


class TestRoom(unittest.TestCase):
    def test_code_alphabet_and_len(self):
        code = generate_room_code()
        self.assertEqual(len(code), 8)
        self.assertTrue(all(c in ROOM_ALPHABET for c in code))
        # Sem caracteres confundíveis pra digitar na mão.
        self.assertFalse(set(code) & set("0O1IL"))

    def test_peer_id_and_url(self):
        self.assertEqual(peer_id_for_room("ABCD2345"),
                         "mao-na-mira-abcd2345")
        self.assertEqual(
            phone_url("https://462juvino.github.io/"
                      "controle-celular.html", "ABCD2345"),
            "https://462juvino.github.io/controle-celular.html"
            "?sala=ABCD2345")
        self.assertIn("sala%3DABCD2345",
                      qr_image_url(phone_url("https://x/y", "ABCD2345")))

    def test_normalize_room(self):
        self.assertEqual(normalize_room(" ab-cd 2345 zz "),
                         "ABCD2345")


class TestMapper(unittest.TestCase):
    def test_center_is_middle(self):
        m = PhoneAimMapper(range_deg=50)
        self.assertEqual(m.update(200.0, 80.0), (0.5, 0.5))
        self.assertTrue(m.calibrated)

    def test_turn_right_moves_right_up_moves_up(self):
        m = PhoneAimMapper(range_deg=50)
        m.update(200.0, 80.0)
        # Girar pra direita diminui o alpha: mira vai pra direita.
        x, _ = m.update(187.5, 80.0)
        self.assertAlmostEqual(x, 0.75)
        # Levantar a ponta aumenta o beta: mira sobe (y menor).
        _, y = m.update(200.0, 92.5)
        self.assertAlmostEqual(y, 0.25)

    def test_alpha_wraps_around_zero(self):
        self.assertEqual(wrap180(359.0 - 1.0), -2.0)
        m = PhoneAimMapper(range_deg=50)
        m.update(359.0, 80.0)
        x, _ = m.update(1.0, 80.0)   # girou 2° pra esquerda
        self.assertAlmostEqual(x, 0.5 - 2.0 / 50.0)

    def test_clamps_to_screen(self):
        m = PhoneAimMapper(range_deg=50)
        m.update(200.0, 80.0)
        self.assertEqual(m.update(100.0, 170.0), (1.0, 0.0))

    def test_calibrate_recenters(self):
        m = PhoneAimMapper(range_deg=50)
        m.update(200.0, 80.0)
        m.update(180.0, 60.0)
        m.calibrate()
        self.assertFalse(m.calibrated)
        self.assertEqual(m.update(180.0, 60.0), (0.5, 0.5))

    def test_invert_and_range_validation(self):
        m = PhoneAimMapper(range_deg=50, invert_x=True)
        m.update(200.0, 80.0)
        x, _ = m.update(187.5, 80.0)
        self.assertAlmostEqual(x, 0.25)
        with self.assertRaises(ValueError):
            PhoneAimMapper(range_deg=1)


class TestParseEvent(unittest.TestCase):
    def test_valid_events(self):
        self.assertEqual(parse_event({"type": "shoot"}),
                         {"type": "shoot"})
        ev = parse_event({"type": "aim", "alpha": 10, "beta": 80.5})
        self.assertEqual(ev["gamma"], 0.0)
        self.assertEqual(ev["alpha"], 10.0)

    def test_garbage_rejected(self):
        for raw in (None, "shoot", {}, {"type": "hack"},
                    {"type": "aim", "alpha": "x", "beta": 1},
                    {"type": "aim", "alpha": float("nan"),
                     "beta": 1},
                    {"type": "aim", "beta": 1}):
            self.assertIsNone(parse_event(raw), raw)


class TestSession(unittest.TestCase):
    def test_aim_shoot_reload_start_coin(self):
        out = FakeOut()
        s = PhoneGunSession(range_deg=50)
        s.handle({"type": "connected"}, out, now=0.0)
        self.assertTrue(s.connected)
        s.handle({"type": "aim", "alpha": 200.0, "beta": 80.0,
                  "gamma": 0.0}, out, now=0.1)
        self.assertEqual(out.moves[-1], (0.5, 0.5))
        s.handle({"type": "aim", "alpha": 187.5, "beta": 80.0,
                  "gamma": 0.0}, out, now=0.2)
        s.handle({"type": "shoot"}, out, now=0.3)
        # Tiro move pra mira atual antes de clicar (Duck Hunt).
        self.assertEqual(out.moves[-1], (0.75, 0.5))
        self.assertEqual(out.clicks, ["left"])
        s.handle({"type": "reload"}, out, now=0.4)
        self.assertEqual(out.clicks, ["left", "right"])
        s.handle({"type": "start"}, out, now=0.5)
        s.handle({"type": "coin"}, out, now=0.6)
        self.assertEqual(out.keys, ["1", "5"])

    def test_shoot_cooldown(self):
        out = FakeOut()
        s = PhoneGunSession(shoot_cooldown_s=0.18)
        s.handle({"type": "shoot"}, out, now=1.0)
        s.handle({"type": "shoot"}, out, now=1.05)
        s.handle({"type": "shoot"}, out, now=1.30)
        self.assertEqual(out.clicks, ["left", "left"])

    def test_disconnect_status(self):
        out = FakeOut()
        s = PhoneGunSession()
        s.handle({"type": "connected"}, out, now=0.0)
        s.handle({"type": "disconnected"}, out, now=1.0)
        self.assertFalse(s.connected)
        self.assertIn("desconectou", s.status)


class TestHostPage(unittest.TestCase):
    def test_page_has_qr_peer_and_room(self):
        html = host_page_html("ABCD2345",
                              "https://462juvino.github.io/"
                              "controle-celular.html", "tok123")
        self.assertIn(PEERJS_CDN, html)
        self.assertIn("mao-na-mira-abcd2345", html)
        self.assertIn("controle-celular.html?sala=ABCD2345", html)
        self.assertIn("api.qrserver.com", html)
        self.assertIn("tok123", html)
        self.assertNotIn("firebase", html.lower())


class TestServer(unittest.TestCase):
    def test_localhost_host_and_event_token(self):
        server = PhoneGunServer(room="ABCD2345")
        try:
            host_url = server.start()
            self.assertTrue(host_url.startswith("http://127.0.0.1:"))
            with urllib.request.urlopen(host_url, timeout=5) as resp:
                page = resp.read().decode("utf-8")
            self.assertIn("ABCD2345", page)

            def post(token, payload):
                req = urllib.request.Request(
                    host_url + "evento?t=" + token,
                    data=json.dumps(payload).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST")
                return urllib.request.urlopen(req, timeout=5)

            # Sem o token da sessão, site qualquer não injeta tiro.
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                post("errado", {"type": "shoot"})
            self.assertEqual(ctx.exception.code, 403)
            self.assertEqual(server.drain(), [])

            with post(server.token, {"type": "shoot"}) as resp:
                self.assertEqual(resp.status, 200)
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                post(server.token, {"type": "hack"})
            self.assertEqual(ctx.exception.code, 400)
            self.assertEqual(server.drain(), [{"type": "shoot"}])
        finally:
            server.stop()


class TestConfigCliSetup(unittest.TestCase):
    def test_phone_config_roundtrip_and_players_forced(self):
        cfg = Config(aim_mode="phone", players=2,
                     phone_range_deg=40)
        self.assertEqual(cfg.players, 1)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            cfg.save(path)
            loaded = Config.load(path)
        self.assertEqual(loaded.aim_mode, "phone")
        self.assertEqual(loaded.phone_range_deg, 40.0)
        self.assertIn("controle-celular.html", loaded.phone_url)

    def test_invalid_aim_mode_and_range(self):
        with self.assertRaises(ValueError):
            Config(aim_mode="telepatia")
        with self.assertRaises(ValueError):
            Config(phone_range_deg=999)

    def test_cli_phone_flags(self):
        args = build_parser().parse_args(
            ["--aim-mode", "phone", "--phone-range", "35"])
        self.assertEqual(args.aim_mode, "phone")
        self.assertEqual(args.phone_range, 35.0)

    def test_setup_notes(self):
        self.assertIn("Celular pistola",
                      aim_note_text(Config(aim_mode="phone")))
        self.assertIn("QR", aim_note_text(Config(aim_mode="phone")))
        self.assertIn("1 jogador",
                      players_note_text(Config(aim_mode="phone")))
        self.assertIn("Mão na câmera", aim_note_text(Config()))


if __name__ == "__main__":
    unittest.main()
