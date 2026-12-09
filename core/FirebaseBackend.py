import copy
import json
import queue
import re
import threading
import time
from pathlib import Path

try:
    import requests
except ImportError: 
    requests = None

EMAIL_DOMAIN = "snake.example.com"
USER_RE = re.compile(r"^[A-Za-z0-9_]{3,16}$")
AUTH_URL = "https://identitytoolkit.googleapis.com/v1/accounts:"
TOKEN_URL = "https://securetoken.googleapis.com/v1/token"
TIMEOUT = 8
SYNC_KEYS = ("best_score", "coins", "runs", "best_boards", "perks")

ERRORS = {
    "EMAIL_EXISTS": "Ese usuario ya existe",
    "EMAIL_NOT_FOUND": "Ese usuario no existe",
    "INVALID_PASSWORD": "Usuario o contraseña incorrectos",
    "INVALID_LOGIN_CREDENTIALS": "Usuario o contraseña incorrectos",
    "WEAK_PASSWORD": "La contraseña necesita al menos 6 caracteres",
    "TOO_MANY_ATTEMPTS_TRY_LATER": "Demasiados intentos, esperá un rato",
    "USER_DISABLED": "Esta cuenta está deshabilitada",
    "OPERATION_NOT_ALLOWED": "Activá Email/Contraseña en Firebase Authentication",
    "API_KEY_INVALID": "La api_key de firebase_config.json no es válida",
}


class CloudError(Exception):
    pass


class Cloud:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.cfg_path = self.folder / "firebase_config.json"
        self.session_path = self.folder / "session.json"
        self.api_key = ""
        self.db = ""
        self.configured = False
        self.uid = None
        self.username = None
        self.status = ""
        self.status_error = False
        self.busy = False
        self.sync_ok = True
        self.sync_error = ""
        self._id = None
        self._refresh = None
        self._exp = 0.0
        self._results = queue.Queue()
        self._tlock = threading.Lock()
        self._plock = threading.Lock()
        self._pending = None
        self._pushing = False
        self._load_config()

    # ---------- configuración ----------
    def _load_config(self):
        if requests is None:
            print("[firebase] falta 'requests' (pip install requests): modo offline")
            return
        try:
            cfg = json.loads(self.cfg_path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            print("[firebase] no hay firebase_config.json: modo offline")
            return
        except Exception as e:
            print(f"[firebase] no pude leer firebase_config.json ({e}): modo offline")
            return
        key = str(cfg.get("api_key", "")).strip()
        db = str(cfg.get("database_url", "")).strip().rstrip("/")
        if not key or not db or "PEGA" in key or "PEGA" in db:
            print("[firebase] firebase_config.json sin completar: modo offline")
            return
        self.api_key, self.db, self.configured = key, db, True
        print("[firebase] configurado")

    @property
    def logged_in(self):
        return self.uid is not None

    def _call(self, method, url, **kw):
        try:
            return requests.request(method, url, timeout=TIMEOUT, **kw)
        except Exception:
            raise CloudError("Sin conexión con Firebase")

    @staticmethod
    def _json(r):
        try:
            return r.json()
        except Exception:
            return {}

    def _auth_post(self, endpoint, body):
        r = self._call("POST", AUTH_URL + endpoint, params={"key": self.api_key}, json=body)
        j = self._json(r)
        if r.status_code != 200:
            msg = ((j or {}).get("error") or {}).get("message", "")
            code = msg.split(" : ")[0].strip()
            raise CloudError(ERRORS.get(code, f"Error de Firebase: {msg or r.status_code}"))
        return j

    def _set_tokens(self, id_token, refresh, expires, uid):
        self._id, self._refresh, self.uid = id_token, refresh, uid
        self._exp = time.time() + int(expires)

    def _ensure_token(self):
        with self._tlock:
            if self._id and time.time() < self._exp - 60:
                return
            if not self._refresh:
                raise CloudError("Sesión vencida, entrá de nuevo")
            r = self._call("POST", TOKEN_URL, params={"key": self.api_key},
                           data={"grant_type": "refresh_token", "refresh_token": self._refresh})
            j = self._json(r)
            if r.status_code != 200:
                raise CloudError("Sesión vencida, entrá de nuevo")
            self._set_tokens(j["id_token"], j["refresh_token"], j["expires_in"], j["user_id"])
            self._save_session()

    def _db(self, method, path, body=None, params=None, use_auth=True):
        p = dict(params or {})
        if use_auth:
            self._ensure_token()
            p["auth"] = self._id
        r = self._call(method, f"{self.db}/{path}.json", params=p, json=body)
        if r.status_code in (401, 403):
            raise CloudError("Sin permiso en la base de datos (revisá las reglas)")
        if r.status_code >= 400:
            raise CloudError(f"Error de la base de datos ({r.status_code})")
        return self._json(r)

    def _save_session(self):
        try:
            self.session_path.write_text(
                json.dumps({"username": self.username, "refresh_token": self._refresh}), encoding="utf-8")
        except OSError:
            pass

    def _read_session(self):
        try:
            s = json.loads(self.session_path.read_text(encoding="utf-8"))
            return s if s.get("refresh_token") else None
        except Exception:
            return None

    def _drop_session(self):
        try:
            self.session_path.unlink()
        except OSError:
            pass

    def has_session(self):
        return self.configured and self._read_session() is not None

    def _run(self, kind, fn, msg=""):
        if kind == "auth":
            if self.busy:
                return
            self.busy = True
            self.status, self.status_error = msg, False

        def work():
            try:
                payload, ok = fn(), True
            except CloudError as e:
                payload, ok = str(e), False
            except Exception as e:
                payload, ok = f"Error inesperado: {e}", False
            if kind == "auth":
                self.status, self.status_error = ("", False) if ok else (payload, True)
                self.busy = False
            self._results.put((kind, ok, payload))

        threading.Thread(target=work, daemon=True).start()

    def poll(self):
        """Devuelve los resultados terminados: [(tipo, ok, dato)], tipo = 'auth' | 'ranking'."""
        out = []
        while True:
            try:
                out.append(self._results.get_nowait())
            except queue.Empty:
                return out

    @staticmethod
    def _email(user):
        return f"{user.lower()}@{EMAIL_DOMAIN}"

    @staticmethod
    def _check(user, pw):
        if not USER_RE.match(user):
            raise CloudError("Usuario: 3 a 16 letras, números o _")
        if len(pw) < 6:
            raise CloudError("La contraseña necesita al menos 6 caracteres")

    def sign_in(self, user, pw):
        def work():
            self._check(user, pw)
            j = self._auth_post("signInWithPassword",
                                {"email": self._email(user), "password": pw, "returnSecureToken": True})
            self._set_tokens(j["idToken"], j["refreshToken"], j["expiresIn"], j["localId"])
            remote = self._db("GET", f"users/{self.uid}")
            self.username = (remote or {}).get("username") or user
            self._save_session()
            return remote
        self._run("auth", work, "Entrando...")

    def sign_up(self, user, pw, local_save):
        """Crea la cuenta y sube tu progreso local como punto de partida."""
        def work():
            self._check(user, pw)
            j = self._auth_post("signUp",
                                {"email": self._email(user), "password": pw, "returnSecureToken": True})
            self._set_tokens(j["idToken"], j["refreshToken"], j["expiresIn"], j["localId"])
            self.username = user
            self._save_session()
            try:
                self._write_remote(local_save)
            except Exception as e:  
                self.sync_ok, self.sync_error = False, str(e)
            return copy.deepcopy({k: local_save[k] for k in SYNC_KEYS if k in local_save})
        self._run("auth", work, "Creando cuenta...")

    def auto_login(self):
        sess = self._read_session()
        if not sess:
            return
        self._refresh, self._exp, self.username = sess["refresh_token"], 0.0, sess.get("username")

        def work():
            try:
                self._ensure_token()
            except CloudError as e:
                if "vencida" in str(e):
                    self._drop_session()
                raise
            remote = self._db("GET", f"users/{self.uid}")
            self.username = (remote or {}).get("username") or self.username
            return remote
        self._run("auth", work, f"Entrando como {self.username}...")

    def sign_out(self):
        self.flush()
        with self._plock:
            self._pending = None
        self.uid = self.username = self._id = self._refresh = None
        self._exp = 0.0
        self.sync_ok, self.sync_error = True, ""
        self._drop_session()

    def _write_remote(self, save):
        payload = {k: save[k] for k in SYNC_KEYS if k in save}
        payload["username"] = self.username
        self._db("PUT", f"users/{self.uid}", payload)
        if save.get("best_score", 0) > 0:
            self._db("PUT", f"leaderboard/{self.uid}", {
                "username": self.username,
                "score": int(save["best_score"]),
                "boards": int(save.get("best_boards", 0)),
            })

    def push(self, save):
        """Sube el guardado en segundo plano; si llegan varios seguidos, sube el último."""
        if not self.logged_in:
            return
        with self._plock:
            self._pending = copy.deepcopy(save)
            if self._pushing:
                return
            self._pushing = True
        threading.Thread(target=self._push_loop, daemon=True).start()

    def _push_loop(self):
        while True:
            with self._plock:
                data, self._pending = self._pending, None
                if data is None:
                    self._pushing = False
                    return
            try:
                self._write_remote(data)
                self.sync_ok, self.sync_error = True, ""
            except Exception as e:
                self.sync_ok, self.sync_error = False, str(e)

    def flush(self, timeout=4.0):
        """Espera a que termine de subir (se usa al cerrar el juego)."""
        end = time.time() + timeout
        while (self._pushing or self._pending is not None) and time.time() < end:
            time.sleep(0.05)

    def sync_label(self):
        if not self.logged_in:
            return "Offline"
        if self._pushing or self._pending is not None:
            return "Sincronizando..."
        return "Sincronizado" if self.sync_ok else "Sin sincronizar (se reintenta al guardar)"

    def fetch_ranking(self):
        def work():
            data = self._db("GET", "leaderboard",
                            params={"orderBy": '"score"', "limitToLast": 10}, use_auth=self.logged_in)
            rows = [(str(v.get("username", "?")), int(v.get("score", 0)), int(v.get("boards", 0)))
                    for v in (data or {}).values() if isinstance(v, dict)]
            rows.sort(key=lambda r: -r[1])
            return rows[:10]
        self._run("ranking", work)