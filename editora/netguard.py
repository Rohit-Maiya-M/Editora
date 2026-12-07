"""Safe fetching of user-supplied public URLs (SSRF guard). Stdlib only.
Blocks non-http(s), credentials in URLs, and any host that resolves to loopback, private, link-local,
multicast, reserved or unspecified addresses, checked again on every redirect. Limits bytes, time and redirects.
Known gap: DNS can change between the check and the connect (rebinding); mitigated by pinning the checked IP below."""
import http.client, ipaddress, socket, ssl, urllib.parse

class Blocked(Exception): pass

def _bad(ip):
    a = ipaddress.ip_address(ip)
    return a.is_private or a.is_loopback or a.is_link_local or a.is_multicast or a.is_reserved or a.is_unspecified

def resolve(host, port, allow_private=False):
    try: infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except socket.gaierror as e: raise Blocked(f"cannot resolve {host}: {e}")
    ips = [i[4][0] for i in infos]
    if not ips: raise Blocked(f"no address for {host}")
    if not allow_private:
        for ip in ips:
            if _bad(ip): raise Blocked(f"{host} resolves to a non-public address ({ip}); refused")
    return ips[0]

def fetch(url, timeout=20, max_bytes=2_000_000, max_redirects=4, allow_private=False, ua="Mozilla/5.0 EditoraAI"):
    for _ in range(max_redirects + 1):
        u = urllib.parse.urlsplit(url)
        if u.scheme not in ("http", "https"): raise Blocked("only http and https URLs are allowed")
        if u.username or u.password: raise Blocked("URLs with credentials are refused")
        if not u.hostname: raise Blocked("no host in URL")
        port = u.port or (443 if u.scheme == "https" else 80)
        ip = resolve(u.hostname, port, allow_private)
        path = (u.path or "/") + (("?" + u.query) if u.query else "")
        if u.scheme == "https":
            conn = http.client.HTTPSConnection(ip, port, timeout=timeout, context=ssl.create_default_context())
            # connect to the checked IP but verify the certificate against the real host name
            conn.connect = _tls_connect(conn, ip, port, u.hostname, timeout)
        else:
            conn = http.client.HTTPConnection(ip, port, timeout=timeout)
        try:
            conn.request("GET", path, headers={"Host": u.netloc.split("@")[-1], "User-Agent": ua, "Accept": "text/html,*/*;q=0.5"})
            r = conn.getresponse()
            if r.status in (301, 302, 303, 307, 308):
                loc = r.getheader("Location")
                if not loc: raise Blocked("redirect without Location")
                url = urllib.parse.urljoin(url, loc); continue
            if r.status != 200: raise Blocked(f"HTTP {r.status}")
            data = r.read(max_bytes + 1)
            if len(data) > max_bytes: raise Blocked(f"page larger than {max_bytes} bytes; refused")
            return data.decode("utf-8", "replace")
        finally:
            conn.close()
    raise Blocked("too many redirects")

def _tls_connect(conn, ip, port, host, timeout):
    def go():
        sock = socket.create_connection((ip, port), timeout)
        conn.sock = conn._context.wrap_socket(sock, server_hostname=host)
    return go
