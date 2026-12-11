import httpx

USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) OMatinal/0.1 (personal daily newspaper)"


def client() -> httpx.Client:
    return httpx.Client(timeout=30, follow_redirects=True, headers={"User-Agent": USER_AGENT})
