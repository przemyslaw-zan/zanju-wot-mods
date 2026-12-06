"""Client for the JSON API behind wgmods.net, the official WoT mod portal.

The site has no public API. Its own pages call these endpoints, and this module calls the same ones with the session
cookie of a logged-in browser. The site can change them at any time, so read every field with a default.

Login uses Wargaming.net ID (OpenID), and a script cannot do it. The developer logs in with a browser and pastes the
`sessionid` cookie. This module keeps that value in .tmp/ (gitignored) until the site rejects it.
"""

from __future__ import annotations

import collections
import datetime
import getpass
import json
import mimetypes
import os
import re
import urllib.error
import urllib.parse
import urllib.request
import uuid

from .console import warning
from .paths import REPO_ROOT, TOOLS_DIR

BASE_URL = "https://wgmods.net"
# The portal keeps one account per realm. The maintainer publishes on the EU realm.
REALM = "eu"
OUTPUT_DIR = os.path.join(REPO_ROOT, ".tmp", "wgmods")
SESSION_PATH = os.path.join(OUTPUT_DIR, "session.txt")
# The ID of each mod on the site. The title is not a key, because the sync can change the title.
MANIFEST_PATH = os.path.join(TOOLS_DIR, "wgmods_manifest.json")
_MANIFEST_SCHEMA_VERSION = 1

_USER_AGENT = "Mozilla/5.0 (compatible; zwm)"
_TIMEOUT_SECONDS = 30
_UPLOAD_TIMEOUT_SECONDS = 300

# Values of the `state` field of a mod, from the site's own constants.
MOD_STATES = {
    0: "Draft",
    1: "In review",
    2: "Declined",
    3: "Published",
    4: "Published, update in review",
    5: "Published, update declined",
    6: "Hidden",
}
# Values of the `status` field of a mod version.
VERSION_STATUSES = {0: "In review", 1: "Published", 2: "Declined"}


class WgmodsError(RuntimeError):
    """A request to wgmods.net failed."""


class SessionRejected(WgmodsError):
    """wgmods.net did not accept the session cookie."""


Response = collections.namedtuple("Response", "status headers data")

_SAFE_METHODS = ("GET", "HEAD", "OPTIONS")


class Client:
    """Sends authenticated requests to the wgmods.net API, as the pages of the site do."""

    def __init__(self, sessionid):
        self._cookies = {"sessionid": sessionid, "userrealm": REALM}
        self._settings = None

    def _store_cookies(self, headers):
        for header in headers.get_all("Set-Cookie") or []:
            name, _, value = header.split(";", 1)[0].partition("=")
            if name.strip() and value.strip():
                self._cookies[name.strip()] = value.strip()

    def settings(self):
        """Return the settings that each page of the site holds, such as the list of game versions.

        The page sends them as `window.__SETTINGS__ = JSON.parse("...")`. The GET also gets the CSRF cookie.
        """
        if self._settings is None:
            response = self.send("GET", "/", accept="text/html")
            match = re.search(r'window\.__SETTINGS__ = JSON\.parse\("(.*?)"\);', response.data or "", re.S)
            if not match:
                raise WgmodsError("The home page of wgmods.net has no settings.")
            # The value is a JavaScript string that holds JSON. Its escapes are also valid in JSON.
            self._settings = json.loads(json.loads('"{}"'.format(match.group(1))))
        return self._settings

    def _csrf_token(self):
        """Return the CSRF token that the site wants with each request that changes data.

        The site uses the Django CSRF cookie. Each page sends it, so the GET of the home page gets it.
        """
        if "csrftoken" not in self._cookies:
            self.settings()
        if "csrftoken" not in self._cookies:
            raise WgmodsError("wgmods.net did not send a CSRF token.")
        return self._cookies["csrftoken"]

    def send(
        self,
        method,
        path,
        query=None,
        payload=None,
        accept="application/json",
        headers=None,
        body=None,
        content_type=None,
        timeout=_TIMEOUT_SECONDS,
    ):
        """Send one request and return a Response. An HTTP error status is a Response, not an exception.

        Give a JSON body as payload, or raw bytes as body with their content_type. `data` holds the parsed JSON, or
        the text of the body if it is not JSON.
        """
        url = BASE_URL + path
        if query:
            url += "?" + urllib.parse.urlencode(query)
        all_headers = {"Accept": accept, "X-Requested-With": "XMLHttpRequest", "User-Agent": _USER_AGENT}
        if payload is not None:
            body = json.dumps(payload).encode("utf-8")
            content_type = "application/json; charset=utf-8"
        if content_type:
            all_headers["Content-Type"] = content_type
        if method not in _SAFE_METHODS:
            # Django also compares the Referer with the host on HTTPS, before it compares the tokens.
            all_headers.update({"X-CSRFToken": self._csrf_token(), "Referer": BASE_URL + "/", "Origin": BASE_URL})
        all_headers.update(headers or {})
        all_headers["Cookie"] = "; ".join("{}={}".format(name, value) for name, value in self._cookies.items())

        request = urllib.request.Request(url, data=body, headers=all_headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                status, response_headers, raw = response.status, response.headers, response.read()
        except urllib.error.HTTPError as exc:
            status, response_headers, raw = exc.code, exc.headers, exc.read()
        except urllib.error.URLError as exc:
            raise WgmodsError("Cannot connect to wgmods.net: {}.".format(exc.reason)) from None
        self._store_cookies(response_headers)

        text = raw.decode("utf-8", errors="replace")
        try:
            data = json.loads(text) if text else None
        except ValueError:
            data = text
        return Response(status, response_headers, data)

    def request_json(self, method, path, query=None, payload=None, **kwargs):
        """Send one request and return its JSON. Raise WgmodsError if the site refuses it.

        The keyword arguments go to send().
        """
        response = self.send(method, path, query, payload, **kwargs)
        detail = response.data.get("detail", "") if isinstance(response.data, dict) else ""
        if response.status in (401, 403) and not detail.startswith("CSRF Failed"):
            raise SessionRejected("wgmods.net rejected the session (HTTP {}).".format(response.status))
        if response.status >= 400:
            raise WgmodsError(
                "wgmods.net sent HTTP {} for {} {}: {}".format(response.status, method, path, response.data)
            )
        if isinstance(response.data, str):
            raise WgmodsError("wgmods.net did not send JSON for {} {}.".format(method, path))
        return response.data

    def get_json(self, path, query=None):
        return self.request_json("GET", path, query)

    def owner_mods(self):
        """Return the mods of the logged-in account, as the "To my mods" page shows them."""
        return self.get_json("/api/mods/owner/")

    def mod_details(self, mod_id):
        """Return the data that the edit page of the mod shows, with all of its versions."""
        return self.get_json("/api/mods/{}/owner/".format(mod_id))

    def comments(self, mod_id):
        """Return the moderation comments of the mod."""
        return self.get_json("/api/mods/comments/", {"mod_id": mod_id})

    def game_version_id(self, version):
        """Return the ID that the site gives to a WoT client version, such as 229 for "2.4.2.1"."""
        for item in self.settings().get("gameVersions") or []:
            if item.get("version") == version:
                return item["id"]
        raise WgmodsError("wgmods.net does not list WoT {} yet. Try again later.".format(version))

    def upload_mod_file(self, path):
        """Upload a mod file, and return the ID and the access token of the temporary file that the site keeps.

        The site form sends the file as multipart/form-data, in a field with the name "source".
        """
        boundary = "----zwm{}".format(uuid.uuid4().hex)
        filename = os.path.basename(path)
        with open(path, "rb") as fh:
            content = fh.read()
        body = b"".join(
            [
                "--{}\r\n".format(boundary).encode("ascii"),
                'Content-Disposition: form-data; name="source"; filename="{}"\r\n'.format(filename).encode("utf-8"),
                "Content-Type: {}\r\n\r\n".format(
                    mimetypes.guess_type(filename)[0] or "application/octet-stream"
                ).encode("ascii"),
                content,
                "\r\n--{}--\r\n".format(boundary).encode("ascii"),
            ]
        )
        data = self.request_json(
            "POST",
            "/api/mods/mod_file_upload",
            body=body,
            content_type="multipart/form-data; boundary={}".format(boundary),
            timeout=_UPLOAD_TIMEOUT_SECONDS,
        )
        item = data[0] if isinstance(data, list) and data else data
        if not isinstance(item, dict) or not item.get("id") or not item.get("access_token"):
            raise WgmodsError("The file upload to wgmods.net sent an unknown reply: {}".format(data))
        return item["id"], item["access_token"]

    def add_version(self, payload):
        """Send a new mod version to review. The payload has the fields of the "Adding updates" form."""
        return self.request_json("POST", "/api/mods/versions/", payload=payload)

    def save_mod(self, mod_id, payload):
        """Replace the data of the mod page, as the "Save changes" button does.

        This is a PUT, so the payload must also hold each field that does not change.
        """
        return self.request_json("PUT", "/api/mods/{}/".format(mod_id), payload=payload, headers={"X-API-Version": "2"})


def mod_titles(raw_mod):
    """Return the titles of a mod in all of its description languages."""
    return {loc.get("title", "").strip() for loc in raw_mod.get("localizations") or []} - {""}


def format_timestamp(value):
    """Return an API timestamp in local time as "YYYY-MM-DD HH:MM ZONE", or unchanged if it does not parse.

    The API sends UTC, but the site shows local time. Thus a time without its zone does not agree with the site.
    """
    if not value:
        return ""
    try:
        parsed = datetime.datetime.fromisoformat(value)
    except ValueError:
        return value
    if parsed.tzinfo is None:
        return parsed.strftime("%Y-%m-%d %H:%M")
    return parsed.astimezone().strftime("%Y-%m-%d %H:%M %Z")


def load_session():
    if not os.path.isfile(SESSION_PATH):
        return ""
    with open(SESSION_PATH, encoding="utf-8") as fh:
        return fh.read().strip()


def save_session(sessionid):
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    # The cookie gives access to the account on wgmods.net, so only the owner can read the file.
    fd = os.open(SESSION_PATH, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(sessionid + "\n")


def clear_session():
    if os.path.isfile(SESSION_PATH):
        os.remove(SESSION_PATH)


def prompt_session():
    """Ask the developer to paste the sessionid cookie, and return its value."""
    print("Paste the sessionid cookie of wgmods.net:")
    print("  1. Log in to {} in your browser.".format(BASE_URL))
    print("  2. Open DevTools (F12).")
    print("  3. In the Application tab, open Cookies > {}.".format(BASE_URL))
    print("  4. Copy the value of the sessionid cookie.")
    value = getpass.getpass("sessionid (the input is hidden): ").strip()
    # Also accept "sessionid=<value>", the form that some cookie tools copy.
    if value.startswith("sessionid="):
        value = value[len("sessionid=") :]
    value = value.split(";", 1)[0].strip()
    if not value:
        raise WgmodsError("No sessionid. Paste the value of the sessionid cookie.")
    return value


def connect(relogin=False):
    """Return a client and the mods of the account, with a session that the site accepts.

    Use the saved session if there is one. If the site rejects it, or if relogin is true, ask for a new one.
    """
    sessionid = "" if relogin else load_session()
    if sessionid:
        client = Client(sessionid)
        try:
            return client, client.owner_mods()
        except SessionRejected:
            warning("wgmods.net rejected the saved session. Paste a new sessionid cookie.")
            clear_session()

    sessionid = prompt_session()
    client = Client(sessionid)
    try:
        owner_mods = client.owner_mods()
    except SessionRejected as exc:
        raise WgmodsError(
            "{} Make sure that you are logged in, and copy the sessionid cookie again.".format(exc)
        ) from None
    save_session(sessionid)
    return client, owner_mods


def load_manifest():
    """Return {mod folder name: wgmods.net mod ID} from tools/wgmods_manifest.json."""
    if not os.path.isfile(MANIFEST_PATH):
        return {}
    with open(MANIFEST_PATH, encoding="utf-8") as fh:
        return {name: int(mod_id) for name, mod_id in (json.load(fh).get("mods") or {}).items()}


def save_manifest(mods):
    """Write {mod folder name: wgmods.net mod ID} to tools/wgmods_manifest.json, in the order of the names."""
    manifest = {"schemaVersion": _MANIFEST_SCHEMA_VERSION, "mods": dict(sorted(mods.items()))}
    with open(MANIFEST_PATH, "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2)
        fh.write("\n")
