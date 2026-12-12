"""User-initiated manual acquisition; no bundled PDFs or background updates."""
import hashlib
import os
import ssl
import sys
from pathlib import Path
import tempfile
from urllib.parse import urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, HTTPSHandler
from PySide6.QtPdf import QPdfDocument

DEFAULT_URLS = {lang: f"https://ouman.fi/documentbank/EH-203__manual__{lang}.pdf"
                for lang in ("fi", "en")}
MAX_BYTES = 20 * 1024 * 1024
LINUX_CA_BUNDLES = (
    Path('/etc/pki/tls/certs/ca-bundle.crt'),  # Fedora / RHEL
    Path('/etc/ssl/certs/ca-certificates.crt'),  # Debian / Ubuntu / others
    Path('/etc/ssl/cert.pem'),
)

def validate_url(url):
    p = urlsplit(url)
    if p.scheme != "https" or not p.hostname or p.username or p.password:
        raise ValueError("HTTPS URL without credentials required")
    return url

class HTTPSRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        validate_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)

def bounded_read(stream):
    data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("PDF exceeds 20 MiB")
    return data

def manual_tls_context():
    """Use the host trust store rather than the build machine's OpenSSL path.

    Explicit OpenSSL environment overrides retain their normal semantics.
    Windows and other platforms use Python's default trust discovery.
    Never disable certificate or hostname verification.
    """
    if sys.platform.startswith('linux') and not (
            'SSL_CERT_FILE' in os.environ or 'SSL_CERT_DIR' in os.environ):
        for bundle in LINUX_CA_BUNDLES:
            if bundle.is_file():
                return ssl.create_default_context(cafile=str(bundle))
    return ssl.create_default_context()


def acquire(source, remote=False):
    if remote:
        url = validate_url(source)
        opener = build_opener(HTTPSRedirect(), HTTPSHandler(context=manual_tls_context()))
        with opener.open(url, timeout=15) as stream:
            return bounded_read(stream)
    with open(source, "rb") as stream:
        return bounded_read(stream)

class ManualManager:
    def __init__(self, directory):
        self.directory = Path(directory)

    def path(self, lang):
        if lang not in DEFAULT_URLS:
            raise ValueError("Unknown language")
        return self.directory / f"EH-203__manual__{lang}.pdf"

    @staticmethod
    def inspect(path):
        with open(path, "rb") as stream:
            data = bounded_read(stream)
        if not data.startswith(b"%PDF-"):
            raise ValueError("Not a PDF")
        doc = QPdfDocument(None)
        try:
            if doc.load(str(path)) != QPdfDocument.Error.None_ or doc.pageCount() < 1:
                raise ValueError("Invalid or encrypted PDF")
            return doc.pageCount(), hashlib.sha256(data).hexdigest()
        finally:
            doc.close()

    def install(self, lang, data):
        target = self.path(lang)
        if len(data) > MAX_BYTES:
            raise ValueError("PDF exceeds 20 MiB")
        self.directory.mkdir(parents=True, exist_ok=True)
        fd, name = tempfile.mkstemp(suffix=".pdf", dir=self.directory)
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            info = self.inspect(name)
            os.replace(name, target)
            return info
        finally:
            Path(name).unlink(missing_ok=True)
