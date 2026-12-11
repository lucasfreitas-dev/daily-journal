# O Matinal

A one-page newspaper printed every morning at 06:30 on the HP Smart Tank 584: a briefing,
agenda, weather, curated news, markets, today-in-history and a quote. Written in PT-BR by Claude.
See [SPEC.md](SPEC.md) for the content decisions.

```
VPS (systemd timer 06:20) ── fetch ─ claude -p ─ HTML → PDF ── lp ──► WireGuard ──► hEX ──► HP 584
```

## Configuration

| File | What |
|---|---|
| `.env` | Secrets: `ICAL_URL`, `CLAUDE_CODE_OAUTH_TOKEN`, `PRINTER_QUEUE` (copy from `.env.example`) |
| `config.toml` | Name, city, Claude model, RSS feeds |

- **`ICAL_URL`**: in Google Calendar, go to ⚙ Settings → pick your calendar under *Settings for my calendars* →
  *Integrate calendar* → **Secret address in iCal format**. For several calendars, put the URLs on one line separated by spaces.
- **`CLAUDE_CODE_OAUTH_TOKEN`**: run `claude setup-token` (on any machine logged in with your
  subscription) and paste the token. It's long-lived and uses your subscription, not API credits.

## Run locally

```sh
brew install pango             # WeasyPrint dependency (macOS)
uv venv -p 3.12 && uv pip install -e .
cp .env.example .env           # fill it in
.venv/bin/matinal              # → data/out/YYYY-MM-DD.pdf (+ .html for debugging)
.venv/bin/matinal --edition sunday --date 2026-12-13
.venv/bin/matinal --no-ai      # skip Claude
```

## Deploy (Ubuntu 24.04 VPS)

### 1. Packages and user

```sh
sudo apt update
sudo apt install -y wireguard cups cups-ipp-utils python3-venv rsync \
    libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 fonts-dejavu-core
sudo useradd -r -m -s /bin/bash matinal
sudo mkdir -p /opt/o-matinal && sudo chown matinal: /opt/o-matinal
```

### 2. WireGuard: VPS side

```sh
wg genkey | sudo tee /etc/wireguard/vps.key | wg pubkey     # → VPS_PUBLIC_KEY (keep for step 3)
sudo nano /etc/wireguard/wg0.conf                           # paste deploy/wg0.conf.example; PrivateKey = contents of vps.key
sudo ufw allow 51820/udp                                    # if ufw is on; also open UDP 51820 in your provider's firewall
```

### 3. WireGuard: Mikrotik side

Edit `deploy/mikrotik.rsc` (fill in `<VPS_PUBLIC_IP>` and `<VPS_PUBLIC_KEY>`) and paste it into the
hEX terminal (WinBox → New Terminal, or SSH). The last command prints the hEX **public key**. Put it in the
VPS `wg0.conf` as `<MIKROTIK_PUBLIC_KEY>`, then:

```sh
sudo systemctl enable --now wg-quick@wg0
sudo wg show                      # should show "latest handshake: X seconds ago"
```

The hEX dials out to the VPS, so this works even if your ISP puts you behind CGNAT. The firewall
lets the VPS reach **only** `192.168.88.30:631` (IPP). Nothing else in your LAN is reachable.

### 4. Printer queue (CUPS, driverless)

```sh
ipptool -tv ipp://192.168.88.30/ipp/print get-printer-attributes.test | head   # tunnel + printer OK?
sudo lpadmin -p matinal -E -v ipp://192.168.88.30/ipp/print -m everywhere
sudo lpoptions -p matinal -o media=iso_a4_210x297mm
echo "teste O Matinal" | lp -d matinal                                         # prints a test line
```

### 5. App

From your Mac:

```sh
rsync -av --exclude .venv --exclude data --exclude .env --exclude .git ./ <vps>:/tmp/o-matinal/
```

On the VPS:

```sh
sudo rsync -a /tmp/o-matinal/ /opt/o-matinal/ && sudo chown -R matinal: /opt/o-matinal
sudo -iu matinal
curl -fsSL https://claude.ai/install.sh | bash          # Claude Code → ~/.local/bin/claude
cd /opt/o-matinal
python3 -m venv .venv && .venv/bin/pip install -e .
cp .env.example .env && nano .env                         # ICAL_URL, CLAUDE_CODE_OAUTH_TOKEN, PRINTER_QUEUE=matinal
.venv/bin/matinal --print                                 # full end-to-end test
exit
```

### 6. Schedule

```sh
sudo cp /opt/o-matinal/deploy/matinal.service /opt/o-matinal/deploy/matinal.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now matinal.timer
systemctl list-timers matinal.timer        # next run: 06:20 BRT
journalctl -u matinal -n 50                # logs of the last run
```

## Updating

Run the same `rsync` from step 5, then `sudo rsync -a /tmp/o-matinal/ /opt/o-matinal/ && sudo chown -R matinal: /opt/o-matinal`.
If dependencies changed, also run `.venv/bin/pip install -e .`.

## Failure behaviour

If a source fails, its section is left out of the page and listed in the footer. If Claude fails,
the page prints the raw headlines and data with no briefing or quote.
