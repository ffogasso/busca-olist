"""Cliente local para leitura de contatos do Olist ERP."""
import base64
import ctypes as ct
import hashlib
import json
import os
import re
import secrets
import time
import unicodedata
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, parse_qs, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler

REDIRECT = "http://127.0.0.1:45719/retorno"
OIDC = "https://accounts.tiny.com.br/realms/tiny/protocol/openid-connect/"
CONTACTS = "https://api.tiny.com.br/public-api/v3/contatos"
SAVED = Path(os.getenv("LOCALAPPDATA", str(Path.home()))) / "BuscaOlist" / "aplicativo.bin"


class Aviso(Exception):
    pass


def protect(data, decrypt=False):
    if os.name != "nt":
        raise Aviso("O armazenamento das chaves requer o Windows.")
    class Blob(ct.Structure):
        _fields_ = [("n", ct.c_uint32), ("data", ct.c_void_p)]
    raw = ct.create_string_buffer(data)
    src, dest = Blob(len(data), ct.addressof(raw)), Blob()
    lib = ct.windll.crypt32
    func = lib.CryptUnprotectData if decrypt else lib.CryptProtectData
    if not func(ct.byref(src), None, None, None, None, 1, ct.byref(dest)):
        raise Aviso("Não foi possível acessar as chaves neste perfil do Windows. Configure novamente.")
    try:
        return ct.string_at(dest.data, dest.n)
    finally:
        ct.windll.kernel32.LocalFree(ct.c_void_p(dest.data))


def save_config(client, secret):
    data = protect(json.dumps([client, secret]).encode())
    SAVED.parent.mkdir(parents=True, exist_ok=True)
    tmp = SAVED.with_suffix(".tmp")
    tmp.write_bytes(data)
    tmp.replace(SAVED)


def load_config():
    return json.loads(protect(SAVED.read_bytes(), True))


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def request_json(req):
    with build_opener(NoRedirect()).open(req, timeout=25) as resp:
        data = json.load(resp)
    if not isinstance(data, dict):
        raise Aviso("Resposta inesperada da Olist. Tente novamente.")
    return data


def authorize(client, stop):
    state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(56)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    reply = {}
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def setup(self):
            super().setup()
            self.connection.settimeout(3)

        def do_GET(self):
            parts = urlsplit(self.path)
            q = parse_qs(parts.query)
            if (self.headers.get("Host") != urlsplit(REDIRECT).netloc or
                parts.path != "/retorno" or not secrets.compare_digest(q.get("state", [""])[0].encode(), state.encode())):
                self.send_error(400)
                return
            reply["code"] = q.get("code", [""])[0]
            body = ("Autorização recebida. Volte ao programa Busca Olist." if reply["code"]
                    else "Autorização cancelada. Volte ao programa.").encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy", "default-src 'none'")
            self.end_headers()
            self.wfile.write(body)
    try:
        server = HTTPServer(("127.0.0.1", 45719), Handler)
    except OSError:
        raise Aviso("Porta local 45719 ocupada. Feche outra cópia do programa e tente novamente.")
    with server:
        server.timeout = .4
        params = dict(client_id=client, redirect_uri=REDIRECT, response_type="code", scope="openid",
                      state=state, code_challenge=challenge, code_challenge_method="S256")
        if not webbrowser.open(OIDC + "auth?" + urlencode(params)):
            raise Aviso("Defina um navegador padrão no Windows para abrir a Olist.")
        end = time.monotonic() + 240
        while not reply and time.monotonic() < end and not stop.is_set():
            server.handle_request()
    if not reply.get("code"):
        raise Aviso("Login cancelado ou expirado. Confira o endereço de retorno na Olist.")
    return dict(grant_type="authorization_code", code=reply["code"], redirect_uri=REDIRECT, code_verifier=verifier)


def normalize(name):
    return unicodedata.normalize("NFC", " ".join(str(name or "").split())).casefold()


def match(name, records):
    """Exige correspondência exata e única após normalizar espaços e caixa."""
    hits = [r for r in records if normalize(r.get("nome")) == normalize(name)]
    if not hits:
        return "", "Nome não encontrado"
    if len(hits) != 1:
        return "", "Nome repetido"
    r = hits[0]
    if r.get("situacao") in ("I", "E"):
        return "", "Cadastro inativo"
    for field in ("celular", "telefone"):
        number = str(r.get(field) or "").strip()
        if not number:
            continue
        digits = re.sub(r"[^0-9]", "", number)
        if (re.fullmatch(r"\+?[0-9 ().-]+", number) and 8 <= len(digits) <= 15 and len(set(digits)) > 1):
            return number, "Sugestão por nome"
    return "", "Sem número válido"


class Client:
    def __init__(self, client, secret, stop, report):
        self.client, self.secret, self.stop, self.report = client, secret, stop, report
        self.next_call = 0
        self.refresh = ""
        self.expires = 0

    def connect(self):
        self.report("Autorize o acesso na página da Olist aberta no navegador.")
        self.token(authorize(self.client, self.stop))

    def token(self, params):
        body = urlencode(dict(params, client_id=self.client, client_secret=self.secret)).encode()
        try:
            data = request_json(Request(OIDC + "token", data=body))
        except HTTPError:
            raise Aviso("A Olist recusou a autenticação. Verifique o aplicativo, as chaves e a URL de retorno.")
        if not data.get("access_token"):
            raise Aviso("A Olist não liberou o acesso. Confira as permissões.")
        self.access = data["access_token"]
        self.refresh = data.get("refresh_token") or self.refresh
        self.expires = time.monotonic() + max(1, int(data.get("expires_in", 300)) - 35)

    def renew(self):
        if self.refresh:
            self.token(dict(grant_type="refresh_token", refresh_token=self.refresh))
        else:
            self.connect()

    def wait(self, delay):
        if self.stop.wait(max(0, delay)):
            raise Aviso("Consulta cancelada.")

    def get(self, name, offset):
        renewed = False
        for attempt in range(5):
            self.wait(self.next_call - time.monotonic())
            if time.monotonic() >= self.expires:
                self.renew()
                renewed = True
            self.next_call = time.monotonic() + 2.1
            path = CONTACTS + "?" + urlencode(dict(nome=name, limit=100, offset=offset))
            try:
                return request_json(Request(path, headers={"Authorization": "Bearer " + self.access, "Accept": "application/json"}))
            except HTTPError as e:
                if e.code == 401 and not renewed and self.refresh:
                    self.renew()
                    renewed = True
                    continue
                if e.code in (401, 403):
                    raise Aviso("Verifique se o aplicativo e o usuário podem ler Contatos nesta conta.")
                if e.code == 429:
                    retry = e.headers.get("Retry-After", "")
                    delay = int(retry) if retry.isdigit() else 62
                    self.report("Limite da Olist atingido. Aguardando para retomar…")
                    self.wait(max(delay, 3))
                elif 500 <= e.code < 600:
                    self.wait(3 * (attempt + 1))
                else:
                    raise Aviso(f"A consulta foi recusada pela Olist (HTTP {e.code}).")
            except (URLError, TimeoutError):
                self.wait(3 * (attempt + 1))
        raise Aviso("A Olist não completou as consultas. Confira a conexão e tente de novo mais tarde.")

    def lookup(self, name):
        """Percorre todas as páginas antes de sugerir um único contato."""
        hits, offset, total = [], 0, None
        while True:
            page = self.get(name, offset)
            rows, meta = page.get("itens"), page.get("paginacao") or {}
            if not isinstance(rows, list) or not isinstance(meta.get("total"), int):
                raise Aviso("Resposta de contatos incompleta. Verifique a versão da API.")
            if total is None:
                total = meta["total"]
            if (total != meta["total"] or meta.get("offset", offset) != offset or
                    (not rows and offset < total) or offset + len(rows) > total):
                return "", "Consulta incompleta"
            hits.extend(r for r in rows if normalize(r.get("nome")) == normalize(name))
            offset += len(rows)
            if offset >= total or len(hits) > 1:
                return match(name, hits)
            if offset >= 1000:
                return "", "Muitos resultados"
