"""Linux, Python -I -B. Single-source local page locator."""
import argparse
import contextlib
import hashlib
import hmac
import http.client
import json
import os
import pwd
import re
import resource
import secrets
import shutil
import ssl
import stat
import sys
import time
import unicodedata
from pathlib import Path

HOST = "www.nsndepot.com"
TARGET = "/Files/library/TM/M9/TM-5-2350-262-20-1/TM-5-2350-262-20-1.pdf"
URL = "https://" + HOST + TARGET
AGENT = "Workshop-LocalIndexer/1.0 (Python http.client)"
GIB = 1024**3
PROJECT = Path(__file__).resolve().parents[1]
SHA256 = "a8d4ed3feaf9aa906fde6420cc38b9e78350de07353d97bb150be9e99cd0124a"
SIZE = 22_104_727
PAGES = 776
CACHE = ".workshop-private"
FILE = "g1-v1-" + SHA256 + ".idx"
MAGIC = b"Workshop-v1\0real\0" + bytes.fromhex(SHA256)
MAX_INDEX = 32 * 1024**2
MAX_WORDS = 20_000
MAX_KEYS = 100_000
MASK_BYTES = (PAGES + 7) // 8
BLOCK = 65536
DIR_FLAGS = os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY | os.O_CLOEXEC
IN_FLAGS = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC
BAD = "Validation failed."
USAGE = ("Use python -I -B with index [--source-pdf PATH] [--search] or search. "
         "Both support --private-root ABSOLUTE_0700_DIRECTORY outside Shared and repositories. "
         "Supply one search line on stdin.\n")


class Stop(ValueError):
    pass


def require(ok, message=BAD):
    if not ok:
        raise Stop(message)


def limit_memory():
    # Never relax an inherited soft or hard limit.
    current = resource.getrlimit(resource.RLIMIT_AS)
    cap = min([2 * GIB] + [n for n in current if n != resource.RLIM_INFINITY])
    resource.setrlimit(resource.RLIMIT_AS, (cap, cap))


def budget(path, starting=False):
    require(os.getloadavg()[0] <= (6 if starting else 8), "Load hold.")
    require(shutil.disk_usage(path).free >= 30 * GIB, "Disk hold.")
    with open("/proc/meminfo", encoding="ascii") as stream:
        available = next(int(s.split()[1]) for s in stream if s.startswith("MemAvailable:"))
    require(available >= 6 * GIB // 1024, "Memory hold.")


def private_root(option):
    root = Path(option) if option is not None else Path(pwd.getpwuid(os.getuid()).pw_dir)
    require(root.anchor == "/" and ".." not in root.parts and root != Path("/"),
            "Absolute private root required.")
    require(not root.is_relative_to(PROJECT), "Project directory rejected.")
    require(not {"Shared", ".git", "fontes-pdf", CACHE}.intersection(root.parts), "Invalid private root.")
    require(not root.is_relative_to(Path(__file__).resolve().parent), "Script directory rejected.")
    require((root / CACHE) not in Path(__file__).resolve().parents)
    return root


def present(fd, name):
    try:
        os.stat(name, dir_fd=fd, follow_symlinks=False)
    except FileNotFoundError:
        return False
    return True


def exclude_repo(fd):
    # Reject every .git entry, including an empty directory or a dangling link.
    require(not present(fd, ".git"), "Repository path rejected.")
    require(not (present(fd, "HEAD") and present(fd, "objects")), "Bare repository rejected.")


def check_parent(fd, explicit):
    info = os.fstat(fd)
    require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid(), "Private root owner rejected.")
    mode = stat.S_IMODE(info.st_mode)
    if explicit:
        require(mode == 0o700, "Private root requires mode 0700.")
    else:
        # The home itself can be traversable. Its private cache must be 0700.
        require(not mode & 0o022, "Unsafe home permissions.")


@contextlib.contextmanager
def directory(path, private=False):
    """Traverse an absolute Linux path from / without following symbolic links."""
    require(path.anchor == "/" and ".." not in path.parts)
    fd = os.open("/", DIR_FLAGS)
    try:
        if private:
            exclude_repo(fd)
        for part in path.parts[1:]:
            child = os.open(part, DIR_FLAGS, dir_fd=fd)
            os.close(fd)
            fd = child
            if private:
                exclude_repo(fd)
        yield fd
    finally:
        os.close(fd)


@contextlib.contextmanager
def cache_directory(root, create, explicit):
    with directory(root, private=True) as parent:
        check_parent(parent, explicit)
        budget(parent, starting=True)
        if create:
            try:
                os.mkdir(CACHE, 0o700, dir_fd=parent)
            except FileExistsError:
                pass
        fd = os.open(CACHE, DIR_FLAGS, dir_fd=parent)
        try:
            info = os.fstat(fd)
            exclude_repo(fd)
            require(info.st_uid == os.getuid() and stat.S_IMODE(info.st_mode) == 0o700)
            budget(fd, starting=True)
            yield fd
        finally:
            os.close(fd)


def read_exact(stream, size, deadline, folder=None):
    require(0 < size <= max(SIZE, MAX_INDEX))
    data = bytearray()
    next_check = 0
    while len(data) < size:
        if folder is not None and len(data) >= next_check:
            budget(folder)
            next_check = len(data) + 1024**2
        require(time.monotonic() < deadline, "Read timeout.")
        part = stream.read(min(BLOCK, size - len(data)))
        require(part and len(part) <= size - len(data))
        data.extend(part)
    require(not stream.read(1) and time.monotonic() < deadline)
    if folder is not None:
        budget(folder)
    return bytes(data)


def check_response(response):
    require(isinstance(response.status, int) and 100 <= response.status <= 599)
    require(response.status == 200,
            f"HTTP {int(response.status)}. Stopped. Use --source-pdf with an authorized local copy.")
    headers = response.headers
    require(headers.get_all("Content-Encoding", []) in ([], ["identity"]))
    require("Content-Range" not in headers and "Location" not in headers)
    size = headers.get_all("Content-Length", [])
    chunked = headers.get_all("Transfer-Encoding", [])
    require((not chunked and size in ([], [str(SIZE)]))
            or (not size and chunked == ["chunked"]))


def download(folder):
    try:
        return fetch(folder)
    except ssl.SSLError:
        raise Stop("TLS failed. Use --source-pdf with an authorized local copy.") from None
    except (http.client.HTTPException, OSError):
        raise Stop("HTTPS failed. Use --source-pdf with an authorized local copy.") from None


def fetch(folder):
    # Direct TLS connection. No URL argument, proxy discovery, cookies or redirects.
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.load_default_certs()
    require(ctx.check_hostname and ctx.verify_mode == ssl.CERT_REQUIRED)
    end = time.monotonic() + 120
    conn = http.client.HTTPSConnection(HOST, 443, timeout=15, context=ctx)
    try:
        conn.request("GET", TARGET, headers={"User-Agent": AGENT,
                     "Accept-Encoding": "identity", "Connection": "close"})
        with conn.getresponse() as response:
            check_response(response)
            return read_exact(response, SIZE, end, folder)
    finally:
        conn.close()


def local_source(name, folder):
    path = Path(name).absolute()
    with directory(path.parent) as parent:
        before = os.stat(path.name, dir_fd=parent, follow_symlinks=False)
        require(stat.S_ISREG(before.st_mode) and before.st_size == SIZE)
        fd = os.open(path.name, IN_FLAGS, dir_fd=parent)
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(fd)
            require(os.path.samestat(before, info) and info.st_size == SIZE)
            return read_exact(stream, SIZE, time.monotonic() + 60, folder)


def verify_source(data):
    require(len(data) == SIZE and hmac.compare_digest(hashlib.sha256(data).hexdigest(), SHA256),
            "Source rejected.")
    return data


# Constrain even the printed-page output to a small, non-prose grammar.
FOLIO = (r"(?:[1-4]-[1-9][0-9]{0,2}(?:\.[1-9][0-9]?)?|INDEX[ -][1-9][0-9]?"
         r"|i{1,3}|iv|vi{0,3}|ix|xi{0,3}|xiv|[a-hAB])")
EDGE = re.compile(r"(?:Change [1-4] )?(" + FOLIO + r")"
                  r"(?: \([1-4]-[0-9]{1,3}(?:\.[0-9]+)? [Bb]lank\))?(?: Change [1-4])?")
TOKEN = re.compile(r"[a-z]{2,40}")
OMIT = re.compile(r"\b(?:torqu[a-z]*|tighten[a-z]*|newtons?|pounds?|lbf?|lbs?|nm|"
                  r"armou?r[a-z]*|combat|weapon[a-z]*|serial|ammunition|machinegun)\b"
                  r"|\b(?:n\s*[-·.]?\s*m|ft\s*[-·.]?\s*lbs?)\b", re.IGNORECASE)


def tokens(text):
    clean = unicodedata.normalize("NFKC", text).lower()
    if OMIT.search(clean):
        return set()
    return {t for t in re.split(r"[\W_]+", clean) if TOKEN.fullmatch(t)}


def query(line):
    require(0 < len(line) <= 256)
    text = line.decode("ascii").strip().lower()
    require(re.fullmatch(r"[a-z]+(?:[ \t-]+[a-z]+)*", text) and not OMIT.search(text),
            "Query unavailable.")
    parts = re.split(r"[ \t-]+", text)
    require(1 <= len(parts) <= 8 and all(TOKEN.fullmatch(p) for p in parts), "Query unavailable.")
    return set(parts)


def page_data(page):
    # Text layer only. No OCR, rendering, annotations, embedded content or links.
    words = page.get_text("words")
    require(len(words) <= MAX_WORDS)
    height = page.cropbox.height
    require(height > 0)
    lines = {}
    for x0, y0, x1, y1, word, block, line, order in words:
        require(len(word) <= 2048)
        lines.setdefault((block, line), []).append((order, word, (y0 + y1) / 2))
    candidates, terms = set(), set()
    for group in lines.values():
        group.sort()
        text = " ".join(w for _, w, _ in group)
        if all(y < height * .10 or y > height * .90 for _, _, y in group):
            match = EDGE.fullmatch(" ".join(text.split()))
            if match:
                candidates.add(match[1])
                continue
        terms.update(tokens(text))
    return (next(iter(candidates)) if len(candidates) == 1 else None), terms


def term_key(salt, term):
    return hashlib.sha256(salt + term.encode("ascii")).digest()


def extract(data, folder):
    # No path is reopened between digest verification and parsing.
    verify_source(data)
    import pymupdf
    salt = secrets.token_bytes(32)
    labels, postings = [], {}
    with pymupdf.open(stream=data, filetype="pdf") as doc:
        require(doc.is_pdf and not doc.needs_pass and len(doc) == PAGES)
        for offset in range(PAGES):
            budget(folder)
            label, terms = page_data(doc.load_page(offset))
            labels.append(label)
            for term in terms:
                key = term_key(salt, term)
                postings[key] = postings.get(key, 0) | (1 << offset)
            require(len(postings) <= MAX_KEYS)
    require(postings)
    return labels, postings, salt


def pack(labels, postings, salt):
    # Fixed widths: only folios, salted term digests and page bitsets.
    body = bytearray(MAGIC + salt)
    for label in labels:
        body.extend((label or "").encode("ascii").ljust(16, b"\0"))
    for key in sorted(postings):
        body.extend(key)
        body.extend(postings[key].to_bytes(MASK_BYTES, "big"))
    require(len(body) + 32 <= MAX_INDEX)
    return bytes(body) + hashlib.sha256(body).digest()


def unpack(blob):
    require(len(blob) <= MAX_INDEX and blob.startswith(MAGIC))
    body = blob[:-32]
    require(hmac.compare_digest(hashlib.sha256(body).digest(), blob[-32:]))
    i = len(MAGIC)
    salt = body[i:i+32]
    i += 32
    width = 32 + MASK_BYTES
    count, rem = divmod(len(body) - i - 16 * PAGES, width)
    require(0 < count <= MAX_KEYS and rem == 0)
    labels = []
    for _ in range(PAGES):
        label = body[i:i+16].rstrip(b"\0").decode("ascii")
        require(not label or re.fullmatch(FOLIO, label))
        labels.append(label or None)
        i += 16
    postings = {}
    for _ in range(count):
        key = body[i:i+32]
        mask = int.from_bytes(body[i+32:i+width], "big")
        require(key not in postings and 0 < mask < 1 << PAGES)
        postings[key] = mask
        i += width
    return labels, postings, salt


def load(folder):
    before = os.stat(FILE, dir_fd=folder, follow_symlinks=False)
    require(stat.S_ISREG(before.st_mode))
    fd = os.open(FILE, IN_FLAGS, dir_fd=folder)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(fd)
        require(os.path.samestat(before, info) and info.st_uid == os.getuid()
                and info.st_nlink == 1 and stat.S_IMODE(info.st_mode) == 0o600
                and 0 < info.st_size <= MAX_INDEX)
        return unpack(read_exact(stream, info.st_size, time.monotonic() + 60, folder))


def save(folder, blob):
    unpack(blob)
    flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW | os.O_CLOEXEC
    fd = os.open(FILE, flags, 0o600, dir_fd=folder)
    with os.fdopen(fd, "wb") as file:
        require(file.write(blob) == len(blob))
        file.flush()
        os.fsync(fd)
    os.fsync(folder)


def locate(index, terms):
    labels, postings, salt = index
    mask = (1 << PAGES) - 1
    require(terms)
    for term in terms:
        mask &= postings.get(term_key(salt, term), 0)
    return [{"pdf_page": pos, "printed_page": label}
            for pos, label in enumerate(labels, 1) if mask & (1 << (pos-1))]


def parse_options(args):
    require(sys.flags.isolated and sys.dont_write_bytecode)
    parser = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    parser.add_argument("action", choices=("index", "search"))
    parser.add_argument("--source-pdf", action="append")
    parser.add_argument("--private-root", action="append")
    parser.add_argument("--search", action="store_true")
    opts = parser.parse_args(args)
    building = opts.action == "index"
    require(building or not (opts.source_pdf or opts.search))
    require(not opts.source_pdf or len(opts.source_pdf) == 1)
    require(not opts.private_root or len(opts.private_root) == 1)
    root = private_root(opts.private_root[0] if opts.private_root else None)
    return opts, root


def run(args):
    if args in (["--help"], ["-h"]):
        return USAGE
    opts, root = parse_options(args)
    building = opts.action == "index"
    terms = query(sys.stdin.buffer.readline(257)) if not building or opts.search else None
    explicit = opts.private_root is not None
    with cache_directory(root, building, explicit) as folder:
        data = verify_source(local_source(opts.source_pdf[0], folder)) if opts.source_pdf else None
        try:
            index = load(folder)
        except FileNotFoundError:
            require(building, "No local index.")
            if data is None:
                data = download(folder)
            budget(folder)
            blob = pack(*extract(data, folder))
            # Recheck ancestors and directory identity before exclusive creation.
            with directory(root, private=True) as parent:
                check_parent(parent, explicit)
                current = os.stat(CACHE, dir_fd=parent, follow_symlinks=False)
                require(os.path.samestat(current, os.fstat(folder)))
                require(current.st_uid == os.getuid() and stat.S_IMODE(current.st_mode) == 0o700)
                exclude_repo(folder)
                budget(folder)
                save(folder, blob)
            index = load(folder)
            require(pack(*index) == blob)
        return "" if terms is None else json.dumps(locate(index, terms), separators=(",", ":")) + "\n"


def main():
    # Suppress native diagnostics and argument echoes, including C-level writes.
    out, err = os.dup(1), os.dup(2)
    with open(os.devnull, "wb") as null:
        os.dup2(null.fileno(), 1)
        os.dup2(null.fileno(), 2)
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    for key in ("SSLKEYLOGFILE", "SSL_CERT_FILE", "SSL_CERT_DIR"):
        os.environ.pop(key, None)
    try:
        limit_memory()
        result = run(sys.argv[1:])
    except MemoryError:
        os.write(err, b"Memory limit reached.\n")
        return 2
    except Stop as exc:
        os.write(err, (str(exc) + "\n").encode("ascii"))
        return 2
    except (OSError, ValueError, OverflowError, RuntimeError, TypeError, ImportError, SystemExit, KeyboardInterrupt):
        os.write(err, b"G1 unavailable.\n")
        return 2
    if result:
        with os.fdopen(out, "wb") as target:
            target.write(result.encode("ascii"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
