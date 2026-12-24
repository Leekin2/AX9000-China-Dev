#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Xiaomi AX9000 (RA70) Global -> China Developer 1.0.140 Gecis ve Guvenlik Araci (v2.2)
- Bootloader-guvenli (SBL1 / APPSBL / CDT / MIBIB / TZ bolumlerine dokunmaz)
- Cift Yuva (Dual-Boot) izolasyonu + ubinfo -a donanim NAND geri okuma dogrulamasi
- Flash sonrasi SSH kilitlenmesini, mtd23 (cfg_bak) eski Global geri yuklemesini ve
  Global dnsmasq cokmesini onleyen temiz /data/etc hazirlama
- Sifreli SSH (Dropbear v2017.75 ssh-rsa uyumlu Paramiko 3.x), HDR1/HDR2 .bin ayiklama,
  cift taraf SHA-256, PC ham bdata yedegi, boot-only SSH kaliciligi ve
  0-saniye DOCKER-USER + PPPoE + IPv6 (ICMPv6/DHCPv6 guvenli) kalici WAN kalkani.
"""

import base64
import datetime
import getpass
import glob
import hashlib
import http.server
import ipaddress
import os
import re
import shlex
import socket
import socketserver
import struct
import sys
import tempfile
import threading
import time

import paramiko
import requests

# Windows UTF-8 konsol destegi
if sys.platform == "win32":
    try:
        import ctypes
        ctypes.windll.kernel32.SetConsoleOutputCP(65001)
        ctypes.windll.kernel32.SetConsoleCP(65001)
    except Exception:
        pass
    os.system("")

VERSION = "2.2"
EXPECTED_UBI_SHA256 = "3fcb6f0c45c5a9fae4fc5ce3f9562a4d608c7b83d6d4ce05bbcfb9009d5ef81c"
EXPECTED_UBI_SIZE = 44040192

WEAK_PASSWORDS = {
    "root", "admin", "password", "123456", "12345678",
    "123456789", "qwerty", "xiaomi", "miwifi", "ax9000",
}


# --- Konsol Renkleri ---
def color(text, code):
    return f"\033[{code}m{text}\033[0m"


def c_green(text): return color(text, "1;32")
def c_red(text): return color(text, "1;31")
def c_yellow(text): return color(text, "1;33")
def c_cyan(text): return color(text, "1;36")
def c_bold(text): return color(text, "1")


# --- Dogrulama & Yardimci Fonksiyonlar ---
def validate_ipv4(ip_str):
    try:
        ipaddress.IPv4Address(ip_str.strip())
        return True
    except ValueError:
        return False


def validate_strong_password(pwd):
    if not pwd or len(pwd) < 8:
        return False, "Sifre en az 8 karakter olmalidir."
    if pwd.lower() in WEAK_PASSWORDS:
        return False, "Varsayilan veya zayif bir sifre kullanilamaz."
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in pwd):
        return False, "Sifre kontrol karakteri iceremez."
    return True, ""


def sh_quote(val):
    return shlex.quote(val)


def compute_file_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest().lower()


def extract_sha256_from_output(output):
    m = re.search(r"\b([0-9a-fA-F]{64})\b", output or "")
    return m.group(1).lower() if m else None


def check_paramiko_dropbear_compat():
    """
    AX9000 Dropbear v2017.75 yalnizca ssh-rsa anahtarini sunar.
    Paramiko 4.0+ ssh-rsa anahtar tipini Transport._key_info icinden kaldirdi.
    """
    key_info = getattr(paramiko.Transport, "_key_info", {})
    if "ssh-rsa" in key_info:
        return True, paramiko.__version__
    return False, (
        f"Kurulu Paramiko surumu ({paramiko.__version__}) eski AX9000 Dropbear (ssh-rsa) "
        "sunucusunu desteklemiyor!\n"
        "Cozum: pip install \"paramiko>=3.4.0,<4.0.0\" (veya pip install -r requirements.txt)"
    )


def get_app_dir():
    """PyInstaller (.exe) ve Python kaynak calistirmasinda guvenilir uygulama dizini."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def extract_ubi_from_xiaomi_bin(bin_path, out_ubi_path):
    """
    Xiaomi HDR1 / HDR2 firmware kapsayicisindan (.bin) root.ubi / ubi bolumunu ayiklar.
    - HDR1: 8 bolum ofseti bayt 16..48
    - HDR2: 8 bolum ofseti bayt 48..80
    """
    with open(bin_path, "rb") as f:
        header = f.read(80)
        if len(header) < 48 or header[:4] not in (b"HDR1", b"HDR2"):
            return False, "Dosya gecerli bir Xiaomi HDR1/HDR2 (.bin) paketi degil."

        fmt = header[:4].decode("ascii")
        if fmt == "HDR2":
            if len(header) < 80:
                return False, "HDR2 ustbilgisi eksik."
            file_offsets = struct.unpack("<8I", header[48:80])
        else:
            file_offsets = struct.unpack("<8I", header[16:48])

        for off in file_offsets:
            if off == 0:
                continue
            f.seek(off)
            entry_hdr = f.read(48)
            if len(entry_hdr) < 48:
                continue
            magic, _flash_off, size, _ftype, _pad, raw_name = struct.unpack("<IIIHH32s", entry_hdr)
            if magic != 0x0000BABE:
                continue
            name = raw_name.split(b"\x00", 1)[0].decode("ascii", errors="ignore").strip()
            if name.lower() in ("root.ubi", "rootfs.ubi") or name.lower().endswith(".ubi"):
                remaining = size
                first_chunk = True
                with open(out_ubi_path, "wb") as out_f:
                    while remaining > 0:
                        chunk = f.read(min(65536, remaining))
                        if not chunk:
                            return False, f"'{name}' bolumu eksik okundu."
                        if first_chunk:
                            if not chunk.startswith(b"UBI#"):
                                return False, f"'{name}' bolumu gecerli bir UBI# imaji degil."
                            first_chunk = False
                        out_f.write(chunk)
                        remaining -= len(chunk)
                return True, f"{fmt} paketinden '{name}' ({size} bayt) cikarildi."

    return False, f"{fmt} paketinde .ubi bolumu bulunamadi."


def locate_firmware_payload(search_dirs=None):
    """
    Programin yaninda veya calisma dizininde harici root_1.0.140.ubi veya
    miwifi_ra70_all_develop_1.0.140.bin dosyasini arar (EXE icine gomulu ROM tasimaz).
    """
    if search_dirs is None:
        exe_dir = get_app_dir()
        cwd = os.path.abspath(os.getcwd())
        search_dirs = [exe_dir] if exe_dir == cwd else [exe_dir, cwd]

    ubi_candidates = ("root_1.0.140.ubi", "root.ubi")
    bin_candidates = ("miwifi_ra70_all_develop_1.0.140.bin",)

    for d in search_dirs:
        for name in ubi_candidates:
            p = os.path.join(d, name)
            if os.path.isfile(p):
                return p, "ubi"
        for name in bin_candidates:
            p = os.path.join(d, name)
            if os.path.isfile(p):
                return p, "bin"
        # Benzer adli Xiaomi RA70 1.0.140 .bin dosyalarini da yakala
        for p in sorted(glob.glob(os.path.join(d, "*1.0.140*.bin"))):
            if os.path.isfile(p):
                return p, "bin"
    return None, None


def prepare_verified_ubi(search_dirs=None):
    """
    root_1.0.140.ubi (veya .bin icinden cikarilan root.ubi) dosyasini tam boyut ve
    SHA-256 ile dogrular. Basarisiz olursa gecici dosyayi temizler.
    """
    found_path, kind = locate_firmware_payload(search_dirs)
    if not found_path:
        return None, None, (
            "'root_1.0.140.ubi' veya 'miwifi_ra70_all_develop_1.0.140.bin' bulunamadi.\n"
            "Lutfen firmware dosyasini programla ayni klasore koyun."
        )

    cleanup_path = None
    ubi_path = found_path

    if kind == "bin":
        tmp_fd, tmp_ubi = tempfile.mkstemp(prefix="ax9000_root_", suffix=".ubi")
        os.close(tmp_fd)
        ok, msg = extract_ubi_from_xiaomi_bin(found_path, tmp_ubi)
        if not ok:
            try:
                os.remove(tmp_ubi)
            except OSError:
                pass
            return None, None, f"HDR1 ayiklama hatasi: {msg}"
        print(c_cyan(f"[-] {msg}"))
        ubi_path = tmp_ubi
        cleanup_path = tmp_ubi

    actual_size = os.path.getsize(ubi_path)
    if actual_size != EXPECTED_UBI_SIZE:
        if cleanup_path:
            try:
                os.remove(cleanup_path)
            except OSError:
                pass
        return None, None, (
            f"Imaj boyutu uyumsuz! ({actual_size} bayt != beklenen {EXPECTED_UBI_SIZE} bayt)"
        )

    sha256_calc = compute_file_sha256(ubi_path)
    if sha256_calc != EXPECTED_UBI_SHA256:
        if cleanup_path:
            try:
                os.remove(cleanup_path)
            except OSError:
                pass
        return None, None, (
            "Imaj SHA-256 dogrulamasi BASARISIZ!\n"
            f"  Hesaplanan : {sha256_calc}\n"
            f"  Beklenen   : {EXPECTED_UBI_SHA256}"
        )

    return ubi_path, cleanup_path, None


def parse_ubinfo_volumes(ubinfo_all_output):
    """
    `ubinfo -a /dev/ubi2` ciktisindan hacim sayisini ve {isim: vol_id} eslesmesini cikarir.
    Not: `ubinfo /dev/ubi2` (-a olmadan) hacim isimlerini yazmaz!
    """
    vol_match = re.search(r"Volumes count:\s*(\d+)", ubinfo_all_output or "")
    vol_count = int(vol_match.group(1)) if vol_match else 0

    volumes = {}
    current_id = None
    for line in (ubinfo_all_output or "").splitlines():
        m_id = re.search(r"Volume ID:\s*(\d+)", line)
        if m_id:
            current_id = int(m_id.group(1))
            continue
        m_name = re.search(r"Name:\s*(\S+)", line)
        if m_name and current_id is not None:
            volumes[m_name.group(1).strip()] = current_id
            current_id = None
    return vol_count, volumes


# --- Sifreli SSH Oturumu (Dropbear v2017.75 Uyumlu Paramiko) ---
class RouterSSH:
    def __init__(self, host, password, username="root", port=22, timeout=10):
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.timeout = timeout
        self.client = None

    def connect(self):
        ok_compat, info = check_paramiko_dropbear_compat()
        if not ok_compat:
            raise RuntimeError(info)

        client = paramiko.SSHClient()
        # Yerel LAN router yonetimi (firmware degisiminde host key degisebilir)
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        client.connect(
            hostname=self.host,
            port=self.port,
            username=self.username,
            password=self.password,
            timeout=self.timeout,
            allow_agent=False,
            look_for_keys=False,
            banner_timeout=10,
            auth_timeout=10,
        )
        self.client = client

    def exec_cmd(self, cmd, timeout=30):
        if not self.client:
            raise RuntimeError("SSH oturumu acik degil.")
        _stdin, stdout, stderr = self.client.exec_command(cmd, timeout=timeout)
        out = stdout.read().decode("utf-8", errors="ignore")
        err = stderr.read().decode("utf-8", errors="ignore")
        exit_status = stdout.channel.recv_exit_status()
        combined = out + (("\n" + err) if err else "")
        return combined, exit_status

    def close(self):
        if self.client:
            try:
                self.client.close()
            except Exception:
                pass
            self.client = None


def test_port(ip, port, timeout=2):
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(timeout)
        r = s.connect_ex((ip, port))
        s.close()
        return r == 0
    except Exception:
        return False


def connect_ssh_session(ip, root_pass):
    if not validate_ipv4(ip):
        return None, f"Gecersiz IPv4 adresi: {ip}"

    ok_compat, compat_msg = check_paramiko_dropbear_compat()
    if not ok_compat:
        return None, compat_msg

    if not test_port(ip, 22, timeout=3):
        return None, (
            f"{ip}:22 (SSH) portu kapali!\n"
            "  Sifir / stok Global AX9000 modemlerde SSH fabrikasyon kapalidir.\n"
            "  Bu arac guvenlik nedeniyle gizli exploit calistirmaz.\n"
            "  Once acik kaynak xmir-patcher (https://github.com/openwrt-xiaomi/xmir-patcher)\n"
            "  ile yetkili SSH erisimini acin, ardindan bu araci tekrar calistirin."
        )

    ssh = RouterSSH(ip, root_pass, username="root", port=22, timeout=8)
    try:
        ssh.connect()
        return ssh, None
    except paramiko.AuthenticationException:
        return None, "SSH root sifresi hatali!"
    except paramiko.ssh_exception.IncompatiblePeer as e:
        return None, (
            f"SSH algoritma uyumsuzlugu: {e}\n"
            "  Lutfen Paramiko 3.x kurun: pip install \"paramiko>=3.4.0,<4.0.0\""
        )
    except Exception as e:
        return None, f"SSH baglanti hatasi: {e}"


# --- Router Bilgi Okuyucu (Resmi init_info JSON + HTML Fallback) ---
class XiaomiRouterInfo:
    def __init__(self, ip="192.168.31.1"):
        self.ip = ip
        self.info = {}

    def detect(self, timeout=4):
        # 1. Birincil kaynak: /cgi-bin/luci/api/xqsystem/init_info (gercek romversion & hardware)
        try:
            r = requests.get(f"http://{self.ip}/cgi-bin/luci/api/xqsystem/init_info", timeout=timeout)
            if r.status_code == 200:
                data = r.json()
                if isinstance(data, dict) and (data.get("hardware") or data.get("romversion")):
                    self.info["hardware"] = str(data.get("hardware", "Bilinmiyor")).upper()
                    self.info["rom_version"] = str(data.get("romversion", "Bilinmiyor")).strip()
                    self.info["countrycode"] = str(data.get("countrycode", "Bilinmiyor")).strip()
                    self.info["language"] = str(data.get("language", "Bilinmiyor")).strip()
                    self.info["inited"] = data.get("inited")
                    self.info["serial"] = str(data.get("id", "")).strip()
                    return True
        except Exception:
            pass

        # 2. Yedek kaynak: /cgi-bin/luci/web HTML sayfasi
        try:
            r = requests.get(f"http://{self.ip}/cgi-bin/luci/web", timeout=timeout)
            if r.status_code == 200:
                page = r.text
                hw = re.findall(r"hardware\s*=\s*'([^']+)'", page) or re.findall(r"hardwareVersion:\s*'([^']+)'", page)
                rom = re.search(r"romVersion:\s*'([^']+)'", page)
                self.info["hardware"] = hw[0].upper() if hw else "Bilinmiyor"
                self.info["rom_version"] = rom.group(1).strip() if rom else "Bilinmiyor"
                return True
        except Exception:
            pass
        return False


# --- Yalnizca Yerel LAN Arayuzune Bagli Tek-Dosya HTTP Sunucusu ---
class ReusableTCPServer(socketserver.TCPServer):
    allow_reuse_address = True


class SingleFileServer:
    def __init__(self, file_path, bind_ip="127.0.0.1", port=8998):
        self.file_path = file_path
        self.bind_ip = bind_ip
        self.port = port
        self.httpd = None
        self.thread = None

    def start(self):
        file_path = self.file_path

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self_inner):
                if self_inner.path == "/root_1.0.140.ubi":
                    try:
                        size = os.path.getsize(file_path)
                        self_inner.send_response(200)
                        self_inner.send_header("Content-Type", "application/octet-stream")
                        self_inner.send_header("Content-Length", str(size))
                        self_inner.end_headers()
                        with open(file_path, "rb") as f:
                            while True:
                                chunk = f.read(65536)
                                if not chunk:
                                    break
                                self_inner.wfile.write(chunk)
                    except Exception:
                        self_inner.send_error(500)
                else:
                    self_inner.send_error(404)

            def log_message(self_inner, fmt, *args):
                pass

        try:
            self.httpd = ReusableTCPServer((self.bind_ip, self.port), Handler)
        except OSError:
            if self.port == 0:
                raise
            # 8998 baska bir program tarafindan tutuluyorsa isletim sisteminden bos port al
            self.httpd = ReusableTCPServer((self.bind_ip, 0), Handler)
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def stop(self):
        if self.httpd:
            try:
                self.httpd.shutdown()
                self.httpd.server_close()
            except Exception:
                pass
            self.httpd = None


def get_local_lan_ip(target_ip="192.168.31.1"):
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect((target_ip, 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "192.168.31.2"


def verify_ra70_model(ssh):
    model_raw, _ = ssh.exec_cmd(
        "if [ -r /proc/xiaoqiang/model ]; then cat /proc/xiaoqiang/model; echo ''; else nvram get model; fi",
        timeout=5,
    )
    model_lines = [line.strip() for line in model_raw.splitlines() if line.strip()]
    model_val = model_lines[0] if model_lines else ""
    if not re.search(r"^\s*RA70\s*$", model_val, re.IGNORECASE):
        return False, model_val
    return True, model_val.upper()


def router_file_sha256(ssh, remote_path):
    q = sh_quote(remote_path)
    out, rc = ssh.exec_cmd(
        f"if command -v sha256sum >/dev/null 2>&1; then sha256sum {q}; else openssl dgst -sha256 {q}; fi",
        timeout=30,
    )
    if rc != 0:
        return None
    return extract_sha256_from_output(out)


def download_router_file_verified(ssh, remote_path, local_path):
    """
    Router'daki kucuk ikili yedek dosyasini (bdata) base64 ile SSH uzerinden PC'ye indirir
    ve PC <-> Modem birebir SHA-256 eslesmesini dogrular.
    """
    remote_sha = router_file_sha256(ssh, remote_path)
    if not remote_sha:
        return False, f"Modemdeki {remote_path} dosyasinin SHA-256 degeri hesaplanamadi."

    b64_out, rc = ssh.exec_cmd(
        f"if command -v base64 >/dev/null 2>&1; then base64 {sh_quote(remote_path)}; "
        f"else openssl base64 -A -in {sh_quote(remote_path)}; fi",
        timeout=30,
    )
    if rc != 0 or not b64_out.strip():
        return False, f"Modemden {remote_path} okunamadi."

    try:
        raw_bytes = base64.b64decode("".join(b64_out.split()), validate=True)
    except Exception as e:
        return False, f"Base64 cozme hatasi: {e}"

    with open(local_path, "wb") as f:
        f.write(raw_bytes)

    local_sha = compute_file_sha256(local_path)
    if local_sha != remote_sha:
        try:
            os.remove(local_path)
        except OSError:
            pass
        return False, f"Yedek SHA-256 uyumsuz! (PC: {local_sha} != Modem: {remote_sha})"

    return True, local_sha


def trigger_reboot_safe(ssh):
    """
    Modemi yeniden baslatir. Dropbear baglantiyi aninda keserse hata firlatmaz;
    1 saniyelik arka plan gecikmesiyle temiz SSH cikisi saglar.
    """
    try:
        ssh.exec_cmd("sh -c '(sleep 1; reboot) >/dev/null 2>&1 </dev/null &'", timeout=5)
    except Exception:
        pass


def get_backup_dir():
    backup_folder = os.path.join(get_app_dir(), "Yedekler")
    os.makedirs(backup_folder, exist_ok=True)
    return backup_folder


# --- Router Kabuk Betik Olusturuculari (Birim Testlerle Dogrulanir) ---
def build_ssh_persist_block():
    """Acilista tek sefer calisan, 0 flash asinmali, Telnet kapatan SSH kalicilik blogu."""
    return (
        "# === AX9000 SSH PERSIST START ===\n"
        "NEED_COMMIT=0\n"
        "if [ \"$(nvram get ssh_en)\" != \"1\" ]; then nvram set ssh_en=1; NEED_COMMIT=1; fi\n"
        "if [ \"$(nvram get telnet_en)\" = \"1\" ]; then nvram set telnet_en=0; NEED_COMMIT=1; fi\n"
        "if [ \"$NEED_COMMIT\" = \"1\" ]; then nvram commit; fi\n"
        "if grep -q '= \"release\"' /etc/init.d/dropbear 2>/dev/null; then\n"
        "  sed -i 's/= \"release\"/= \"XXXXXX\"/g' /etc/init.d/dropbear\n"
        "fi\n"
        "/etc/init.d/dropbear enable >/dev/null 2>&1 || true\n"
        "/etc/init.d/dropbear start >/dev/null 2>&1 || true\n"
        "killall telnetd >/dev/null 2>&1 || true\n"
        "# === AX9000 SSH PERSIST END ===\n"
    )


def build_ssh_persist_rc_local_cmd():
    """
    /etc/rc.local icine idempotent boot-only SSH kaliciligi kurar,
    eski v1/v2 1 dakikalik ssh_patch.sh cron'unu temizler ve telnetd'yi kapatir.
    """
    block = build_ssh_persist_block()
    return (
        "if [ -f /etc/crontabs/root ]; then "
        "sed -i '/ssh_patch\\.sh/d' /etc/crontabs/root; "
        "rm -f /etc/crontabs/patches/ssh_patch.sh; "
        "fi; "
        "touch /etc/rc.local; "
        "sed -i '/# === AX9000 SSH PERSIST START ===/,/# === AX9000 SSH PERSIST END ===/d' /etc/rc.local; "
        "cat << 'EOF' > /tmp/ax9000_ssh_persist.sh\n"
        f"{block}"
        "EOF\n"
        "if grep -q '^exit 0' /etc/rc.local; then "
        "awk 'FNR==NR{b=b $0 \"\\n\"; next} /^exit 0/{printf \"%s\", b} {print}' "
        "/tmp/ax9000_ssh_persist.sh /etc/rc.local > /tmp/rc.local.new && mv /tmp/rc.local.new /etc/rc.local; "
        "else cat /tmp/ax9000_ssh_persist.sh >> /etc/rc.local; fi; "
        "chmod +x /etc/rc.local; sh /tmp/ax9000_ssh_persist.sh; rm -f /tmp/ax9000_ssh_persist.sh"
    )


def build_prepare_clean_etc_cmd(rootfs_vol_id, active_slot, target_slot):
    """
    Flash sonrasi iki kritik AX9000 tuzagini ayni anda cozer:
      1) flag_format_overlay=1 kullanilmadigi icin /data/bdata_backup_original.bin silinmez ve
         1.0.140'in CHANNEL='release' kilidi yuzunden SSH kapanip kullanici kilitlenmez.
      2) Yeni yazilan 1.0.140 ubi_rootfs (squashfs) salt-okunur baglanarak tertemiz Cin /etc ve /ini
         dosyalari /data/etc olarak hazirlanir (eski Global dnsmasq --intercept-ip-address artigi = 0),
         eski Global /data/etc resmi dual-boot yolu /data/etc_bak (with_os_<active_slot>) altinda saklanir,
         kullanicinin mevcut root shadow hash'i + yamali dropbear + boot-only rc.local aktarilir!
    """
    vol_id = int(rootfs_vol_id)
    a_slot = int(active_slot)
    t_slot = int(target_slot)
    block = build_ssh_persist_block()
    return (
        "set -e\n"
        f"UBI_VOL=/dev/ubi2_{vol_id}\n"
        f"UBI_BLK=/dev/ubiblock2_{vol_id}\n"
        "MNT=/tmp/ax9000_new_rootfs\n"
        "cleanup() {\n"
        "  umount \"$MNT\" 2>/dev/null || true\n"
        "  rmdir \"$MNT\" 2>/dev/null || true\n"
        "  ubiblock --remove \"$UBI_VOL\" 2>/dev/null || true\n"
        "}\n"
        "trap 'cleanup; rm -rf /data/etc_new /data/ini_new /tmp/ax9000_rc_blk.sh' EXIT\n"
        "command -v ubiblock >/dev/null 2>&1\n"
        "ubiblock --remove \"$UBI_VOL\" 2>/dev/null || true\n"
        "ubiblock --create \"$UBI_VOL\"\n"
        "for _i in 1 2 3 4 5; do [ -b \"$UBI_BLK\" ] && break; sleep 1; done\n"
        "[ -b \"$UBI_BLK\" ]\n"
        "mkdir -p \"$MNT\"\n"
        "mount -t squashfs -o ro \"$UBI_BLK\" \"$MNT\"\n"
        "[ -f \"$MNT/etc/init.d/dropbear\" ] && [ -f \"$MNT/etc/shadow\" ]\n"
        "rm -rf /data/etc_new /data/ini_new\n"
        "cp -a \"$MNT/etc\" /data/etc_new\n"
        "if [ -d \"$MNT/ini\" ]; then cp -a \"$MNT/ini\" /data/ini_new; fi\n"
        # 1.0.140 /rom/etc/config/xiaoqiang sadece 2 satirdir; 90_mount_bind_etc icindeki
        # do_data_mount_fail_recover() <3 satir gorurse mtd23 (cfg_bak) icindeki eski Global
        # /etc/config/* dosyalarini geri yukler!
        # ONEMLI: XQSysUtil.getInitInfo() 'INITTED' anahtari var oldugu an (degeri 'NO' olsa bile!)
        # true doner ve sifirdan ilk kurulum sihirbazini atlar. Bu yuzden INITTED yazilmaz/silinir,
        # PRIVACY='1' + yorum satiri ile >=3 satir garanti edilerek hem cfg_bak engellenir hem
        # tarayicida tertemiz sifirdan ilk kurulum sihirbazi (getInitInfo=false) acilir!
        "mkdir -p /data/etc_new/config\n"
        "if [ -f /data/etc_new/config/xiaoqiang ]; then\n"
        "  sed -i '/option INITTED/d' /data/etc_new/config/xiaoqiang\n"
        "  grep -q \"option PRIVACY\" /data/etc_new/config/xiaoqiang || printf \"\\toption PRIVACY '1'\\n\" >> /data/etc_new/config/xiaoqiang\n"
        "  grep -q \"# clean-cn-1.0.140\" /data/etc_new/config/xiaoqiang || printf \"\\t# clean-cn-1.0.140\\n\" >> /data/etc_new/config/xiaoqiang\n"
        "else\n"
        "  printf \"config core 'common'\\n\\toption wan_port_type '2.5G'\\n\\toption PRIVACY '1'\\n\\t# clean-cn-1.0.140\\n\" > /data/etc_new/config/xiaoqiang\n"
        "fi\n"
        # 1.0.140 CHANNEL='release' dropbear kilidini kaldir
        "sed -i 's/= \"release\"/= \"XXXXXX\"/g' /data/etc_new/init.d/dropbear\n"
        "chmod 0755 /data/etc_new/init.d/dropbear\n"
        # Mevcut yetkili root shadow hash'ini yeni temiz shadow dosyasina aktar
        "ROOT_SHADOW=$(awk -F: '$1==\"root\"{print; exit}' /etc/shadow 2>/dev/null || true)\n"
        "if [ -n \"$ROOT_SHADOW\" ]; then\n"
        "  awk -F: -v r=\"$ROOT_SHADOW\" 'BEGIN{done=0} $1==\"root\"{print r; done=1; next} {print} END{if(!done) print r}' "
        "/data/etc_new/shadow > /data/etc_new/shadow.tmp && mv /data/etc_new/shadow.tmp /data/etc_new/shadow\n"
        "  chmod 0600 /data/etc_new/shadow\n"
        "fi\n"
        # Mevcut dropbear host anahtarlarini koru (varsa)
        "if [ -d /etc/dropbear ] && ls /etc/dropbear/dropbear_* >/dev/null 2>&1; then\n"
        "  mkdir -p /data/etc_new/dropbear\n"
        "  cp -a /etc/dropbear/dropbear_* /data/etc_new/dropbear/ 2>/dev/null || true\n"
        "  chmod 0700 /data/etc_new/dropbear\n"
        "fi\n"
        # Boot-only SSH kaliciligini yeni rc.local icine yerlestir
        "touch /data/etc_new/rc.local\n"
        "cat << 'EOF' > /tmp/ax9000_rc_blk.sh\n"
        f"{block}"
        "EOF\n"
        "if grep -q '^exit 0' /data/etc_new/rc.local; then\n"
        "  awk 'FNR==NR{b=b $0 \"\\n\"; next} /^exit 0/{printf \"%s\", b} {print}' "
        "/tmp/ax9000_rc_blk.sh /data/etc_new/rc.local > /data/etc_new/rc.local.new && mv /data/etc_new/rc.local.new /data/etc_new/rc.local\n"
        "else\n"
        "  cat /tmp/ax9000_rc_blk.sh >> /data/etc_new/rc.local\n"
        "fi\n"
        "chmod +x /data/etc_new/rc.local\n"
        "rm -f /tmp/ax9000_rc_blk.sh\n"
        # Resmi Xiaomi dual-boot isaretcisi ve eski Global /data/etc_bak yedegi
        f"rm -f /data/etc_new/with_os* && touch /data/etc_new/with_os_{t_slot}\n"
        "cleanup\n"
        "rm -rf /data/etc_bak\n"
        "if [ -d /data/etc ]; then\n"
        "  mv /data/etc /data/etc_bak\n"
        f"  rm -f /data/etc_bak/with_os* && touch /data/etc_bak/with_os_{a_slot}\n"
        "fi\n"
        "mv /data/etc_new /data/etc\n"
        "if [ -d /data/ini_new ]; then\n"
        "  rm -rf /data/ini_bak\n"
        "  [ -d /data/ini ] && mv /data/ini /data/ini_bak || true\n"
        "  mv /data/ini_new /data/ini\n"
        "fi\n"
        "trap - EXIT\n"
        "sync\n"
        "echo CLEAN_CN_ETC_READY=1\n"
    )


def build_mi_docker_patch_cmd():
    """
    Yalnizca satirin sonundaki ciplak `rm -rf $MI_DOCKER_PATH` (ve tirnakli/suslu varyantlari)
    hedefler; `rm -rf $MI_DOCKER_PATH/ca-certificates...` gibi alt dosya temizliklerini BOZMAZ.
    Ayrica USB SSD'de halihazirda mi_docker kuruluysa gercek UCI anahtari olan docker_install='1' korunur.
    """
    return (
        "for f in /usr/sbin/mi_docker_disk_manage.sh /etc/init.d/mi_docker; do "
        "if [ -f \"$f\" ]; then "
        "[ -f \"${f}.bak_orig\" ] || cp \"$f\" \"${f}.bak_orig\"; "
        "sed -i "
        "-e 's|rm -rf \\$MI_DOCKER_PATH[[:space:]]*$|logger -t ax9000_guard \"Blocked mi_docker wipe\"|g' "
        "-e 's|rm -rf \"\\$MI_DOCKER_PATH\"[[:space:]]*$|logger -t ax9000_guard \"Blocked mi_docker wipe\"|g' "
        "-e 's|rm -rf \\${MI_DOCKER_PATH}[[:space:]]*$|logger -t ax9000_guard \"Blocked mi_docker wipe\"|g' "
        "-e 's|rm -rf \"\\${MI_DOCKER_PATH}\"[[:space:]]*$|logger -t ax9000_guard \"Blocked mi_docker wipe\"|g' "
        "\"$f\"; "
        "fi; done; "
        "if [ -d /mnt/docker_disk/mi_docker ]; then "
        "uci set mi_docker.settings.docker_install='1' 2>/dev/null && uci commit mi_docker 2>/dev/null || true; "
        "fi"
    )


def build_docker_firewall_cmd():
    """
    /etc/firewall.user icine:
      1) Boot aninda dockerd'den once hazir 0-saniye IPv4 DOCKER-USER WAN DROP (fiziksel WAN + pppoe-wan),
      2) ICMPv6 (NDP/RA) ve DHCPv6 (UDP 547->546) trafigini koruyarak istenmeyen IPv6 WAN baglantilarini
         engelleyen ozel AX9000_WAN6_IN / AX9000_WAN6_FWD zincirleri
    yazar, /etc/config/firewall icine family='any' ile aktif UCI include ekler ve fw3 reload uygular.
    """
    shield_block = (
        "# === AX9000 WAN SHIELD START ===\n"
        "WAN_IF=$(uci -q get network.wan.ifname 2>/dev/null | awk '{print $1}')\n"
        "[ -n \"$WAN_IF\" ] || WAN_IF=eth4\n"
        "WAN_IFS=\"$WAN_IF\"\n"
        "[ \"$WAN_IF\" = \"pppoe-wan\" ] || WAN_IFS=\"$WAN_IFS pppoe-wan\"\n"
        "iptables -N DOCKER-USER 2>/dev/null || true\n"
        "iptables -C FORWARD -j DOCKER-USER 2>/dev/null || iptables -I FORWARD 1 -j DOCKER-USER\n"
        "for _wif in $WAN_IFS; do\n"
        "  iptables -C DOCKER-USER -i \"$_wif\" -m conntrack ! --ctstate RELATED,ESTABLISHED -j DROP 2>/dev/null || \\\n"
        "    iptables -I DOCKER-USER 1 -i \"$_wif\" -m conntrack ! --ctstate RELATED,ESTABLISHED -j DROP\n"
        "done\n"
        "iptables -C DOCKER-USER -j RETURN 2>/dev/null || iptables -A DOCKER-USER -j RETURN\n"
        "if command -v ip6tables >/dev/null 2>&1; then\n"
        "  ip6tables -N AX9000_WAN6_IN 2>/dev/null || true\n"
        "  ip6tables -F AX9000_WAN6_IN\n"
        "  ip6tables -A AX9000_WAN6_IN -m conntrack --ctstate RELATED,ESTABLISHED -j ACCEPT\n"
        "  ip6tables -A AX9000_WAN6_IN -p ipv6-icmp -j ACCEPT\n"
        "  ip6tables -A AX9000_WAN6_IN -p udp --sport 547 --dport 546 -j ACCEPT\n"
        "  ip6tables -A AX9000_WAN6_IN -j DROP\n"
        "  ip6tables -N AX9000_WAN6_FWD 2>/dev/null || true\n"
        "  ip6tables -F AX9000_WAN6_FWD\n"
        "  ip6tables -A AX9000_WAN6_FWD -m conntrack --ctstate RELATED,ESTABLISHED -j ACCEPT\n"
        "  ip6tables -A AX9000_WAN6_FWD -p ipv6-icmp -j ACCEPT\n"
        "  ip6tables -A AX9000_WAN6_FWD -j DROP\n"
        "  for _wif in $WAN_IFS; do\n"
        "    ip6tables -C INPUT -i \"$_wif\" -j AX9000_WAN6_IN 2>/dev/null || ip6tables -I INPUT 1 -i \"$_wif\" -j AX9000_WAN6_IN\n"
        "    ip6tables -C FORWARD -i \"$_wif\" -j AX9000_WAN6_FWD 2>/dev/null || ip6tables -I FORWARD 1 -i \"$_wif\" -j AX9000_WAN6_FWD\n"
        "  done\n"
        "fi\n"
        "# === AX9000 WAN SHIELD END ===\n"
    )
    return (
        "touch /etc/firewall.user; "
        "sed -i '/# AX9000_V2_DOCKER_WAN_SHIELD/d; /# AX9000_V2_IPV6_WAN_SHIELD/d; "
        "/# === AX9000 WAN SHIELD START ===/,/# === AX9000 WAN SHIELD END ===/d' /etc/firewall.user; "
        "cat << 'EOF' >> /etc/firewall.user\n"
        f"{shield_block}"
        "EOF\n"
        "if ! grep -q '/etc/firewall.user' /etc/config/firewall 2>/dev/null; then "
        "uci set firewall.user=include; "
        "uci set firewall.user.type='script'; "
        "uci set firewall.user.path='/etc/firewall.user'; "
        "uci set firewall.user.family='any'; "
        "uci set firewall.user.reload='1'; "
        "uci set firewall.user.enabled='1'; "
        "uci commit firewall; "
        "fi; "
        "fw3 reload >/dev/null 2>&1 || /etc/init.d/firewall reload >/dev/null 2>&1 || true; "
        "sh /etc/firewall.user >/dev/null 2>&1 || true; "
        "WAN_IF=$(uci -q get network.wan.ifname 2>/dev/null | awk '{print $1}'); "
        "[ -n \"$WAN_IF\" ] || WAN_IF=eth4; "
        "echo \"WAN_SHIELD_IF=$WAN_IF+pppoe-wan\""
    )


def print_mihome_tips():
    print("\n" + "-" * 70)
    print(c_bold(c_cyan("  XIAOMI HOME (MI HOME) ESLESTIRME VE GUVENLIK IPUCLARI")))
    print("-" * 70)
    print("  1. Xiaomi Home uygulamasinda Bolge: " + c_green("Cin Anakarasi (Chinese Mainland)") + " olmali.")
    print("  2. Eslestirme sirasinda telefondaki " + c_yellow("VPN / Tailscale / Ozel DNS") + " gecici kapatilmali.")
    print("  3. AdGuard / Pi-hole kullaniyorsaniz su alan adlarina izin verin:")
    print("     miwifi.com, io.mi.com, sdkconfig.xiaomi.com, statusapi.micloud.xiaomi.net")
    print("  4. " + c_red("ONEMLI:") + " Uygulama 'Sistem guncellemesi var' derse " + c_red("ASLA guncelleme yapmayin!"))
    print("     (1.0.140 Dev surumu SSH + Docker + atf=1 icin en kararli surumdur.)")
    print("-" * 70)


# --- [1] CIN GELISTIRICI 1.0.140 GECISI (SIFIR KILITLENME, SIFIR BRICK) ---
def do_flash_process(ip, root_pass):
    print("\n" + "=" * 70)
    print(c_bold("       XIAOMI AX9000 -> CIN GELISTIRICI (1.0.140 DEV) GECISI"))
    print("=" * 70)

    print(c_cyan("[1/7] Imaj dosyasi boyut ve SHA-256 butunlugu dogrulaniyor..."))
    payload_path, cleanup_path, err = prepare_verified_ubi()
    if err:
        print(c_red(f"\n[HATA] {err}"))
        return False
    print(c_green(f"[+] Imaj dogrulandi (SHA-256: {EXPECTED_UBI_SHA256})"))

    try:
        print(c_yellow("\n" + "=" * 70))
        print(c_bold(c_yellow("  DIKKAT: AYAR SIFIRLAMASI VE ELEKTRIK KESINTISI UYARISI")))
        print("=" * 70)
        print(c_yellow("- Gecis sirasinda yeni 1.0.140 icin temiz Wi-Fi/ag ayarlari hazirlanir."))
        print(c_yellow("- Mevcut root SSH sifreniz korunur; eski Global ayarlar /data/etc_bak'ta saklanir."))
        print(c_yellow("- Islem sirasinda modemin elektrik ve Ethernet baglantisini kesmeyin."))
        print(c_yellow("- CountryCode=CN / 30 dBm cikis gucu bazi ulkelerin yasal RF sinirlarini"))
        print(c_yellow("  asabilir; yerel yonetmeliklere uyum sorumlulugu kullaniciya aittir."))
        ans = input(c_bold("\nDevam etmek istiyor musunuz? [E/H]: ")).strip().lower()
        if ans not in ("e", "evet", "y", "yes"):
            print(c_red("Islem kullanici tarafindan iptal edildi."))
            return False

        print(c_cyan(f"\n[2/7] {ip}:22 uzerinden sifreli SSH baglantisi kuruluyor..."))
        ssh, ssh_err = connect_ssh_session(ip, root_pass)
        if not ssh:
            print(c_red(f"[HATA] {ssh_err}"))
            return False
        print(c_green("[+] Sifreli SSH oturumu acildi."))

        try:
            ok_model, model_val = verify_ra70_model(ssh)
            if not ok_model:
                print(c_red(f"\n[HATA] Bu cihaz Xiaomi AX9000 (RA70) degil! Tespit: '{model_val}'"))
                return False
            print(c_green(f"[+] Donanim Modeli Dogrulandi: Xiaomi AX9000 ({model_val})"))

            # Adim 3: NVRAM + BData metin VE ham bdata ikili yedegi (PC'ye SHA-256 dogrulamali)
            backup_folder = get_backup_dir()
            ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            print(c_cyan("[3/7] NVRAM, BData ve ham bdata (/dev/mtd) yedekleri PC'ye indiriliyor..."))
            nvram_data, _ = ssh.exec_cmd("nvram show", timeout=10)
            bdata_data, _ = ssh.exec_cmd("bdata show", timeout=10)

            nvram_path = os.path.join(backup_folder, f"nvram_yedek_{ts}.txt")
            bdata_path = os.path.join(backup_folder, f"bdata_yedek_{ts}.txt")
            with open(nvram_path, "w", encoding="utf-8") as f:
                f.write(nvram_data)
            with open(bdata_path, "w", encoding="utf-8") as f:
                f.write(bdata_data)

            if os.path.getsize(nvram_path) < 100 or os.path.getsize(bdata_path) < 10:
                print(c_red("[HATA] NVRAM/BData metin yedekleri duzgun kaydedilemedi!"))
                return False

            mtd_out, _ = ssh.exec_cmd("cat /proc/mtd", timeout=5)
            m_bdata = re.search(r'(mtd\d+):\s+[0-9a-fA-F]+\s+[0-9a-fA-F]+\s+"bdata"', mtd_out)
            if m_bdata:
                bdata_mtd = m_bdata.group(1)
                ssh.exec_cmd(
                    f"[ -f /data/bdata_backup_original.bin ] || dd if=/dev/{bdata_mtd} of=/data/bdata_backup_original.bin bs=4096 2>/dev/null",
                    timeout=10,
                )
                raw_local = os.path.join(backup_folder, f"bdata_ham_yedek_{ts}.bin")
                ok_dl, dl_info = download_router_file_verified(ssh, "/data/bdata_backup_original.bin", raw_local)
                if not ok_dl:
                    print(c_red(f"[HATA] Ham bdata yedegi PC'ye dogrulanarak indirilemedi: {dl_info}"))
                    return False
                print(c_green(f"[+] Ham BData yedegi PC'ye indirildi ve SHA-256 dogrulandi: {raw_local}"))

            print(c_green(f"[+] Metin yedekleri kaydedildi: {nvram_path}, {bdata_path}"))

            # Dinamik MTD & aktif yuva tespiti
            m_rootfs0 = re.search(r'(mtd\d+):\s+[0-9a-fA-F]+\s+[0-9a-fA-F]+\s+"rootfs"', mtd_out)
            m_rootfs1 = re.search(r'(mtd\d+):\s+[0-9a-fA-F]+\s+[0-9a-fA-F]+\s+"rootfs_1"', mtd_out)
            if not m_rootfs0 or not m_rootfs1:
                print(c_red("[HATA] /proc/mtd icinde 'rootfs' ve 'rootfs_1' tespit edilemedi!"))
                return False

            cmdline, _ = ssh.exec_cmd("cat /proc/cmdline", timeout=5)
            has_rootfs1 = bool(re.search(r"\bubi\.mtd=rootfs_1\b", cmdline))
            has_rootfs0 = bool(re.search(r"\bubi\.mtd=rootfs\b(?!_)", cmdline))

            if has_rootfs1 and not has_rootfs0:
                active_slot, target_slot, target_mtd = 1, 0, m_rootfs0.group(1)
                slot_name = f"1. Yuva (rootfs / {target_mtd})"
            elif has_rootfs0 and not has_rootfs1:
                active_slot, target_slot, target_mtd = 0, 1, m_rootfs1.group(1)
                slot_name = f"2. Yuva (rootfs_1 / {target_mtd})"
            else:
                print(c_red("[HATA] Aktif yuva /proc/cmdline uzerinden guvenli sekilde tespit edilemedi!"))
                return False

            print(c_green(f"[+] Aktif Yuva: {active_slot} | Hedef Bos Yuva: {slot_name}"))

            # Adim 4: Yalnizca yerel LAN arayuzune bagli HTTP sunucusuyla aktarim
            local_ip = get_local_lan_ip(ip)
            server = SingleFileServer(payload_path, bind_ip=local_ip, port=8998)
            server.start()
            print(c_cyan(f"\n[4/7] Imaj yerel LAN sunucusundan ({local_ip}:{server.port}) modeme aktariliyor..."))
            try:
                dl_cmd = (
                    f"curl -fsS --connect-timeout 10 http://{local_ip}:{server.port}/root_1.0.140.ubi -o /tmp/root_1.0.140.ubi || "
                    f"wget -q -O /tmp/root_1.0.140.ubi http://{local_ip}:{server.port}/root_1.0.140.ubi"
                )
                dl_out, dl_rc = ssh.exec_cmd(dl_cmd, timeout=90)
            finally:
                server.stop()

            if dl_rc != 0:
                print(c_red(f"[HATA] Imaj modeme indirilemedi (kod: {dl_rc})."))
                print(c_yellow(f"  Ipucu: Windows Guvenlik Duvari gecici {server.port} portunu engelliyor olabilir."))
                if dl_out.strip():
                    print(c_red(f"  Detay: {dl_out.strip()[-200:]}"))
                ssh.exec_cmd("rm -f /tmp/root_1.0.140.ubi", timeout=5)
                return False

            print(c_cyan("[-] Modemdeki imaj SHA-256 ile dogrulaniyor..."))
            router_sha = router_file_sha256(ssh, "/tmp/root_1.0.140.ubi")
            if router_sha != EXPECTED_UBI_SHA256:
                print(c_red(f"[HATA] Modemdeki dosya SHA-256 uyumsuz! ({router_sha} != {EXPECTED_UBI_SHA256})"))
                ssh.exec_cmd("rm -f /tmp/root_1.0.140.ubi", timeout=5)
                return False
            print(c_green("[+] Modemdeki imaj SHA-256 %100 dogrulandi!"))

            # Adim 5: Bos yuvaya ubiformat + ubinfo -a donanim geri okuma dogrulamasi
            print(c_yellow(f"\n[5/7] {target_mtd} formatlaniyor ve 1.0.140 yaziliyor (30-45 sn)..."))
            flash_res, exit_code = ssh.exec_cmd(
                f"ubiformat /dev/{target_mtd} -y -f /tmp/root_1.0.140.ubi", timeout=180
            )
            if exit_code != 0 or "error" in flash_res.lower() or "flashing eraseblock" not in flash_res.lower():
                print(c_red(f"[KRITIK HATA] ubiformat basarisiz (kod: {exit_code}). Aktif yuva KORUNDU."))
                print(c_red(flash_res.strip()[-300:]))
                ssh.exec_cmd("rm -f /tmp/root_1.0.140.ubi", timeout=5)
                return False

            mtd_num = target_mtd.replace("mtd", "")
            print(c_cyan(f"[-] {target_mtd} NAND geri okuma dogrulamasi (ubiattach + ubinfo -a)..."))
            ssh.exec_cmd(f"ubidetach -d 2 2>/dev/null || true; ubidetach -m {mtd_num} 2>/dev/null || true", timeout=5)
            attach_res, attach_rc = ssh.exec_cmd(f"ubiattach -m {mtd_num} -d 2 2>&1", timeout=15)
            ubinfo_res, _ = ssh.exec_cmd("ubinfo -a /dev/ubi2 2>&1", timeout=10)

            vol_count, vol_map = parse_ubinfo_volumes(ubinfo_res)
            if attach_rc != 0 or vol_count < 2 or "kernel" not in vol_map or "ubi_rootfs" not in vol_map:
                ssh.exec_cmd(f"ubidetach -m {mtd_num} 2>/dev/null || true", timeout=10)
                print(c_red("[KRITIK HATA] UBI dogrulamasi basarisiz! Yuva degistirme IPTAL EDILDI."))
                print(c_red(f"{attach_res}\n{ubinfo_res}"))
                ssh.exec_cmd("rm -f /tmp/root_1.0.140.ubi", timeout=5)
                return False
            rootfs_vol_id = vol_map["ubi_rootfs"]
            print(c_green(f"[+] {target_mtd} UBI ({vol_count} hacim: kernel + ubi_rootfs[vol={rootfs_vol_id}]) dogrulandi!"))

            # Adim 6: Yeni 1.0.140 rootfs'ten tertemiz /data/etc hazirla (SSH koru, Global dnsmasq artigini sifirla!)
            print(c_cyan("[6/7] Yeni 1.0.140 icin temiz /data/etc ve SSH kaliciligi hazirlaniyor..."))
            prep_cmd = build_prepare_clean_etc_cmd(rootfs_vol_id, active_slot, target_slot)
            prep_out, prep_rc = ssh.exec_cmd(prep_cmd, timeout=45)
            ssh.exec_cmd(f"ubidetach -m {mtd_num} 2>/dev/null || true", timeout=10)

            if prep_rc != 0 or "CLEAN_CN_ETC_READY=1" not in prep_out:
                print(c_red("[KRITIK HATA] Temiz /data/etc hazirlanamadi; kilitlenmeyi onlemek icin yuva degistirme IPTAL EDILDI."))
                print(c_red(prep_out.strip()[-300:]))
                ssh.exec_cmd("rm -f /tmp/root_1.0.140.ubi", timeout=5)
                return False
            print(c_green("[+] Temiz 1.0.140 /data/etc hazirlandi (eski Global ayarlar /data/etc_bak'ta, root SSH korundu)."))

            # Adim 7: NVRAM ayarlari (flag_format_overlay=0, atf=1, telnet_en=0, ssh_en=1) ve reboot
            print(c_cyan("[7/7] atf=1 ve NVRAM acilis ayarlari yaziliyor..."))
            nvram_script = (
                "nvram set atf=1 && "
                "nvram set boot_wait=on && "
                "nvram set bootdelay=3 && "
                "nvram set uart_en=1 && "
                "nvram set telnet_en=0 && "
                "nvram set ssh_en=1 && "
                "nvram set CountryCode=CN && "
                f"nvram set flag_boot_rootfs={target_slot} && "
                f"nvram set flag_last_success={target_slot} && "
                "nvram set flag_boot_success=1 && "
                "nvram set flag_try_sys1_failed=0 && "
                "nvram set flag_try_sys2_failed=0 && "
                "nvram set flag_format_overlay=0 && "
                "nvram set flag_ota_reboot=0 && "
                "nvram set restore_defaults=0 && "
                "(nvram unset flag_init_root_pwd 2>/dev/null || true) && "
                "(nvram unset overlay_mount_failed 2>/dev/null || true) && "
                "nvram commit && "
                "rm -f /tmp/root_1.0.140.ubi && sync; sync"
            )
            nv_out, nv_rc = ssh.exec_cmd(nvram_script, timeout=15)
            if nv_rc != 0:
                print(c_red(f"[HATA] NVRAM yazimi basarisiz! Cikti: {nv_out.strip()}"))
                return False

            print(c_cyan("[-] Modem yeniden baslatiliyor..."))
            trigger_reboot_safe(ssh)
        finally:
            ssh.close()

        print(c_yellow("[-] Acilis bekleniyor (1-3 dk, on LED maviye donene kadar dokunmayin)..."))
        time.sleep(25)
        reboot_success = False
        verified_rom = "Bilinmiyor"
        start_wait = time.time()
        while time.time() - start_wait < 240:
            elapsed = int(time.time() - start_wait)
            sys.stdout.write(f"\r[-] Modem bekleniyor ({elapsed} sn)... ")
            sys.stdout.flush()
            time.sleep(4)
            ri = XiaomiRouterInfo(ip)
            if ri.detect(timeout=3):
                verified_rom = ri.info.get("rom_version", "Bilinmiyor")
                reboot_success = True
                break

        print()
        ssh_ready = test_port(ip, 22, timeout=3)
        if reboot_success and "1.0.140" in verified_rom:
            print(c_bold(c_green("\n[+] BASARILI! Modem Cin Gelistirici 1.0.140 Dev ile acildi!")))
            print(c_green(f"    Aktif Surum : {verified_rom} | Web Panel: http://{ip}"))
            print(f"    SSH (22)    : {c_green('ACIK (Mevcut root sifrenizle hazir)') if ssh_ready else c_yellow('HENUZ ACILMADI - 20 sn bekleyip [5] ile kontrol edin')}")
            print(c_yellow(f"    Ilk Kurulum : Tarayicida http://{ip} acin (sifirdan kurulum sihirbazi acilir; eski sekme sifre sorarsa gizli sekme acin veya 'admin' girin)."))
            print(c_yellow("    Sonraki adim: Ilk Wi-Fi kurulumunu yapip RESET ATMAdan sirasiyla [2], [3], [4] ve [5] adimlarini calistirin."))
        elif reboot_success:
            print(c_red(f"\n[UYARI] Modem farkli bir surumle acildi: {verified_rom} (Beklenen: 1.0.140)"))
        else:
            print(c_yellow(f"\n[!] Zaman asimi: On LED maviye donunce http://{ip} adresini kontrol edin."))
        return True
    finally:
        if cleanup_path and os.path.exists(cleanup_path):
            try:
                os.remove(cleanup_path)
            except OSError:
                pass


# --- [2] GUCLU ROOT SSH SIFRESI + ACILIS KALICILIGI + TELNET KAPAMA ---
def do_setup_ssh(ip, current_root_pass):
    print("\n" + "=" * 70)
    print(c_bold("   KALICI & GUVENLI ROOT SSH (GUCLU SIFRE + TELNET KAPAMA)"))
    print("=" * 70)

    ssh, err = connect_ssh_session(ip, current_root_pass)
    if not ssh:
        print(c_red(f"[HATA] {err}"))
        return False

    try:
        ok_model, model_val = verify_ra70_model(ssh)
        if not ok_model:
            print(c_red(f"[HATA] Bu cihaz Xiaomi AX9000 (RA70) degil! ({model_val})"))
            return False

        ans_pwd = input(c_bold("Yeni guclu bir root SSH sifresi belirlemek istiyor musunuz? [E/H, Onerilen: E]: ")).strip().lower()
        if ans_pwd in ("", "e", "evet", "y", "yes"):
            while True:
                new_pwd = getpass.getpass("Yeni Root Sifresi (en az 8 karakter): ")
                ok_p, msg_p = validate_strong_password(new_pwd)
                if not ok_p:
                    print(c_red(f"[!] {msg_p}"))
                    continue
                new_pwd2 = getpass.getpass("Yeni Root Sifresi (tekrar): ")
                if new_pwd != new_pwd2:
                    print(c_red("[!] Sifreler eslesmiyor, tekrar deneyin."))
                    continue
                break

            q_pwd = sh_quote(new_pwd)
            out_p, rc_p = ssh.exec_cmd(f"printf '%s\\n%s\\n' {q_pwd} {q_pwd} | passwd root", timeout=10)
            if rc_p != 0:
                print(c_red(f"[HATA] Root sifresi guncellenemedi: {out_p.strip()}"))
                return False
            print(c_green("[+] Root SSH sifresi guclu sifre ile guncellendi."))

        print(c_cyan("[-] Acilis tabanli kalici SSH (/etc/rc.local) kuruluyor ve Telnet kapatiliyor..."))
        out_rc, rc = ssh.exec_cmd(build_ssh_persist_rc_local_cmd(), timeout=15)
        if rc != 0:
            print(c_red(f"[HATA] SSH kalicilik betigi uygulanamadi: {out_rc.strip()}"))
            return False

        p22 = test_port(ip, 22, timeout=3)
        p23 = test_port(ip, 23, timeout=2)
        print(c_green("[+] Eski 1 dakikalik cron (varsa) temizlendi; acilista tek sefer calisan kalici SSH kuruldu."))
        print(f"    SSH (Port 22)    : {c_green('ACIK') if p22 else c_red('KAPALI')}")
        print(f"    Telnet (Port 23) : {c_green('KAPALI (Guvenli)') if not p23 else c_yellow('ACIK - reboot sonrasi kapanir')}")
        return True
    finally:
        ssh.close()


# --- [3] SAF CN + XIAOMI HOME & KALICI DONANIM BDATA (EU -> CN) ---
def do_pure_cn_conversion(ip, root_pass):
    print("\n" + "=" * 70)
    print(c_bold("   SAF CN + XIAOMI HOME ONARIMI & KALICI DONANIM BDATA (EU -> CN)"))
    print("=" * 70)
    print(c_yellow("[BILGI] Bu islem MiWiFi bulut uclarini Cin (api.miwifi.com) yapar ve"))
    print(c_yellow("        Xiaomi Home eslestirmesi icin PRIVACY='1' acar."))

    ssh, err = connect_ssh_session(ip, root_pass)
    if not ssh:
        print(c_red(f"[HATA] {err}"))
        return False

    try:
        ok_model, model_val = verify_ra70_model(ssh)
        if not ok_model:
            print(c_red(f"[HATA] Bu cihaz Xiaomi AX9000 (RA70) degil! ({model_val})"))
            return False
        print(c_green(f"[+] Donanim dogrulandi: Xiaomi AX9000 ({model_val})"))

        backup_folder = get_backup_dir()
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        bdata_txt, _ = ssh.exec_cmd("bdata show", timeout=8)
        bdata_txt_path = os.path.join(backup_folder, f"bdata_cn_oncesi_{ts}.txt")
        with open(bdata_txt_path, "w", encoding="utf-8") as f:
            f.write(bdata_txt)
        print(c_green(f"[+] BData metin yedegi PC'ye kaydedildi: {bdata_txt_path}"))

        # 1. Yazilim Saf CN & Xiaomi Home onarimi
        print(c_cyan("\n[1/2] Yazilim tarafindaki EU/RU bulut ayarlari & Mi Home baglantisi onariliyor..."))
        cn_cfg_cmds = [
            "uci set miwifi.server.API='api.miwifi.com'",
            "uci set miwifi.server.S='s.miwifi.com'",
            "uci set miwifi.server.APP='app.miwifi.com'",
            "uci set miwifi.server.STUN='stun.miwifi.com'",
            "uci set miwifi.server.BROKER='broker.miwifi.com'",
            "uci commit miwifi",
            "printf \"config miwifi 'server'\\n\\toption CountryCode CN\\n\" > /etc/config/miwifi_host_mapping",
            "uci set server_mapping.dftlocation.location='CN' 2>/dev/null; uci commit server_mapping 2>/dev/null || true",
            "sed -i 's/eu\\.api\\.miwifi\\.com/api.miwifi.com/g' /etc/config/wifishare 2>/dev/null || true",
            "uci set bind.info.status='0' 2>/dev/null; uci set bind.info.record='0' 2>/dev/null; uci set bind.info.remoteID='' 2>/dev/null; uci commit bind 2>/dev/null || true",
            "uci set xiaoqiang.common.PRIVACY='1' 2>/dev/null; uci commit xiaoqiang 2>/dev/null || true",
            "grep -q 'miwifi.com' /etc/hosts || echo '192.168.31.1 miwifi.com router.miwifi.com' >> /etc/hosts",
            "nvram set CountryCode=CN; nvram set atf=1; nvram set boot_wait=on; nvram set ssh_en=1; nvram set telnet_en=0; nvram set uart_en=1; nvram commit",
            "iw reg set CN 2>/dev/null || true",
            "for w in wifi0 wifi1 wifi2 wifi3; do uci set wireless.${w}.country='CN' 2>/dev/null; uci set wireless.${w}.txpwr='max' 2>/dev/null; done; uci commit wireless",
            "/etc/init.d/dnsmasq reload >/dev/null 2>&1 || true",
            "/etc/init.d/messagingagent.sh restart >/dev/null 2>&1 || true",
            "/etc/init.d/miwifi-discovery restart >/dev/null 2>&1 || true",
            "[ -x /etc/init.d/xq_info_sync_mqtt ] && /etc/init.d/xq_info_sync_mqtt restart >/dev/null 2>&1 || true",
        ]
        for cmd in cn_cfg_cmds:
            ssh.exec_cmd(cmd, timeout=8)
        print(c_green("[+] Yazilim CN temizligi ve Mi Home onarimi tamamlandi."))

        # 2. Donanim bdata ham yedegi (PC + Modem SHA-256 dogrulamali)
        mtd_out, _ = ssh.exec_cmd("cat /proc/mtd", timeout=5)
        m_bdata = re.search(r'(mtd\d+):\s+[0-9a-fA-F]+\s+[0-9a-fA-F]+\s+"bdata"', mtd_out)
        m_crash = re.search(r'(mtd\d+):\s+[0-9a-fA-F]+\s+[0-9a-fA-F]+\s+"crash"', mtd_out)
        if not m_bdata:
            print(c_yellow("[!] bdata MTD bolumu bulunamadi, sadece yazilim CN uygulandi."))
            print_mihome_tips()
            return True

        bdata_mtd = m_bdata.group(1)
        ssh.exec_cmd(
            f"[ -f /data/bdata_backup_original.bin ] || dd if=/dev/{bdata_mtd} of=/data/bdata_backup_original.bin bs=4096 2>/dev/null",
            timeout=10,
        )
        raw_local = os.path.join(backup_folder, f"bdata_backup_original_{ts}.bin")
        ok_dl, dl_info = download_router_file_verified(ssh, "/data/bdata_backup_original.bin", raw_local)
        if not ok_dl:
            print(c_red(f"[HATA] Ham bdata yedegi PC'ye dogrulanarak indirilemedi: {dl_info}"))
            print(c_yellow("Guvenlik geregi donanim bdata yazimi IPTAL EDILDI."))
            return False
        print(c_green(f"[+] Ham bdata yedegi PC'ye indirildi (SHA-256: {dl_info}): {raw_local}"))

        raw_cc, _ = ssh.exec_cmd(f"strings /dev/{bdata_mtd} 2>/dev/null | grep CountryCode", timeout=5)
        if "CountryCode=CN" in raw_cc:
            print(c_green(f"\n[2/2] Donanim bdata (/dev/{bdata_mtd}) ZATEN kalici CountryCode=CN."))
            print_mihome_tips()
            return True

        print(c_yellow(f"\n[2/2] Donanim bdata (/dev/{bdata_mtd}) halen EU/Global gorunuyor."))
        print(c_yellow("      Bu islem 2 kez yeniden baslatma gerektirir. Elektrik kesilmemelidir!"))
        ans = input(c_bold("Donanim bdata bolumunu kalici CountryCode=CN yapmak istiyor musunuz? [E/H]: ")).strip().lower()
        if ans not in ("e", "evet", "y", "yes"):
            print(c_cyan("[-] Wi-Fi radyolari CN / max guc ile yeniden yukleniyor..."))
            ssh.exec_cmd("wifi reload >/dev/null 2>&1 </dev/null &", timeout=5)
            print(c_green("[+] Yalnizca yazilim CN uygulandi (Wi-Fi yenilendi), donanim bdata degistirilmedi."))
            print_mihome_tips()
            return True

        if not m_crash:
            print(c_red("[HATA] crash MTD bolumu bulunamadi."))
            return False

        print(c_cyan("[-] bdata yazma izni gecici aciliyor (crash) ve 1. yeniden baslatma yapiliyor..."))
        _, rc_w = ssh.exec_cmd(
            "printf '\\xA5\\x5A\\x00\\x00' > /tmp/crash_unlock.bin && mtd write /tmp/crash_unlock.bin crash && rm -f /tmp/crash_unlock.bin && sync",
            timeout=15,
        )
        if rc_w != 0:
            print(c_red("[HATA] crash bolumu yazilamadi, islem durduruldu."))
            return False
        trigger_reboot_safe(ssh)
    finally:
        ssh.close()

    print(c_yellow("[-] 1. yeniden baslatma bekleniyor (~45-60 sn)..."))
    time.sleep(20)
    online = False
    for _ in range(40):
        time.sleep(3)
        if test_port(ip, 22, timeout=2):
            time.sleep(5)
            online = True
            break
    if not online:
        print(c_red("[HATA] 1. reboot sonrasi SSH (22) erisilemedi."))
        return False

    ssh2, err2 = connect_ssh_session(ip, root_pass)
    if not ssh2:
        print(c_red(f"[HATA] 1. reboot sonrasi SSH baglantisi kurulamadi: {err2}"))
        return False

    try:
        out_c, rc_c = ssh2.exec_cmd(
            "bdata set CountryCode=CN && bdata set boot_wait=on && bdata set ssh_en=1 && "
            "bdata set telnet_en=0 && bdata set uart_en=1 && bdata commit",
            timeout=10,
        )
        verify_raw, _ = ssh2.exec_cmd(f"strings /dev/{bdata_mtd} 2>/dev/null | grep CountryCode", timeout=5)
        if rc_c != 0 or "CountryCode=CN" not in verify_raw:
            print(c_red(f"[HATA] Ham flasta CountryCode=CN dogrulanamadi! ({out_c.strip()} / {verify_raw.strip()})"))
            ssh2.exec_cmd("mtd erase crash && sync", timeout=15)
            return False

        print(c_green(f"[+] Ham flas (/dev/{bdata_mtd}) dogrulandi: CountryCode=CN (telnet_en=0)."))
        print(c_cyan("[-] crash temizleniyor (bdata yazma korumasi geri kilitleniyor) ve son reboot baslatiliyor..."))
        ssh2.exec_cmd("mtd erase crash && sync", timeout=15)
        trigger_reboot_safe(ssh2)
    finally:
        ssh2.close()

    print(c_yellow("[-] Son yeniden baslatma bekleniyor (~45-60 sn)..."))
    time.sleep(20)
    for _ in range(40):
        time.sleep(3)
        if test_port(ip, 80, timeout=2):
            print(c_bold(c_green("\n[+] TAMAMLANDI! Modem donanim bdata dahil Saf CN olarak acildi!")))
            print_mihome_tips()
            return True

    print(c_yellow(f"[!] Acilis uzadi, LED maviye donunce http://{ip} adresini kontrol edin."))
    print_mihome_tips()
    return True


# --- [4] DOCKER WIPE KORUMASI, USB 3.0 & 4 MB TCP TURBO + KALICI WAN KALKANI ---
def do_ax9000_optimizer(ip, root_pass):
    print("\n" + "=" * 70)
    print(c_bold("   AX9000 DOCKER WIPE KORUMASI, USB 3.0 & 4 MB TCP TURBO + WAN KALKANI"))
    print("=" * 70)

    ssh, err = connect_ssh_session(ip, root_pass)
    if not ssh:
        print(c_red(f"[HATA] {err}"))
        return False

    try:
        ok_model, model_val = verify_ra70_model(ssh)
        if not ok_model:
            print(c_red(f"[HATA] Bu cihaz Xiaomi AX9000 (RA70) degil! ({model_val})"))
            return False
        print(c_green(f"[+] Donanim dogrulandi: Xiaomi AX9000 ({model_val})"))

        # 1. mi_docker wipe bug tam hedef yamasi
        print(c_cyan("\n[1/4] Xiaomi mi_docker USB disk silme (wipe) hatasi yamaniyor..."))
        ssh.exec_cmd(build_mi_docker_patch_cmd(), timeout=10)
        print(c_green("[+] mi_docker betikleri yedeklendi (.bak_orig) ve yalnizca kok silme komutlari korumaya alindi."))

        # 2. USB 3.0 & 4 MB TCP Turbo (/etc/rc.local)
        print(c_cyan("\n[2/4] USB 3.0 SSD kararlilik & 4 MB TCP Ag Turbo (/etc/rc.local) yaziliyor..."))
        rc_setup_cmd = (
            "touch /etc/rc.local; "
            "sed -i '/# === AX9000 v2.0 TURBO START ===/,/# === AX9000 v2.0 TURBO END ===/d' /etc/rc.local; "
            "cat << 'EOF' > /tmp/ax9000_v2_turbo.sh\n"
            "# === AX9000 v2.0 TURBO START ===\n"
            "iw reg set CN 2>/dev/null || true\n"
            "sysctl -w vm.overcommit_memory=1 >/dev/null 2>&1\n"
            "sysctl -w vm.dirty_background_bytes=524288 >/dev/null 2>&1\n"
            "sysctl -w vm.dirty_bytes=1572864 >/dev/null 2>&1\n"
            "sysctl -w net.core.rmem_max=4194304 >/dev/null 2>&1\n"
            "sysctl -w net.core.wmem_max=4194304 >/dev/null 2>&1\n"
            "sysctl -w net.ipv4.tcp_rmem='4096 87380 4194304' >/dev/null 2>&1\n"
            "sysctl -w net.ipv4.tcp_wmem='4096 65536 4194304' >/dev/null 2>&1\n"
            "sysctl -w net.core.netdev_max_backlog=2000 >/dev/null 2>&1\n"
            "sysctl -w net.ipv4.tcp_fastopen=3 >/dev/null 2>&1\n"
            "for d in /sys/block/sd*; do\n"
            "  [ -d \"$d/queue\" ] || continue\n"
            "  echo noop > \"$d/queue/scheduler\" 2>/dev/null || echo none > \"$d/queue/scheduler\" 2>/dev/null || true\n"
            "  echo 32 > \"$d/queue/max_sectors_kb\" 2>/dev/null || true\n"
            "  echo 8 > \"$d/queue/nr_requests\" 2>/dev/null || true\n"
            "done\n"
            "# === AX9000 v2.0 TURBO END ===\n"
            "EOF\n"
            "if grep -q '^exit 0' /etc/rc.local; then "
            "awk 'FNR==NR{b=b $0 \"\\n\"; next} /^exit 0/{printf \"%s\", b} {print}' "
            "/tmp/ax9000_v2_turbo.sh /etc/rc.local > /tmp/rc.local.new && mv /tmp/rc.local.new /etc/rc.local; "
            "else cat /tmp/ax9000_v2_turbo.sh >> /etc/rc.local; fi; "
            "chmod +x /etc/rc.local; sh /tmp/ax9000_v2_turbo.sh; rm -f /tmp/ax9000_v2_turbo.sh"
        )
        ssh.exec_cmd(rc_setup_cmd, timeout=12)
        rmem_check, _ = ssh.exec_cmd("cat /proc/sys/net/core/rmem_max /proc/sys/net/ipv4/tcp_fastopen", timeout=5)
        if "4194304" in rmem_check:
            print(c_green("[+] 4 MB TCP Turbo ve USB 3.0 ayarlari aktif & kalici."))
        else:
            print(c_yellow("[!] Turbo blogu /etc/rc.local icine eklendi (reboot sonrasi aktiflesir)."))

        # 3. Kalici IPv4 DOCKER-USER + IPv6 WAN Guvenlik Kalkani
        print(c_cyan("\n[3/4] IPv4 DOCKER-USER + IPv6 WAN Kalkani & /etc/config/firewall baglantisi kuruluyor..."))
        fw_out, _ = ssh.exec_cmd(build_docker_firewall_cmd(), timeout=15)
        m_wan = re.search(r"WAN_SHIELD_IF=(\S+)", fw_out)
        wan_name = m_wan.group(1) if m_wan else "eth4"
        print(c_green(f"[+] IPv4/IPv6 WAN kalkani ({wan_name}) /etc/firewall.user ve /etc/config/firewall icine kalici baglandi!"))

        # 4. Gereksiz baidupan servisini kapat
        print(c_cyan("\n[4/4] Gereksiz baidupan servisi devre disi birakiliyor..."))
        ssh.exec_cmd(
            "if [ -x /etc/init.d/baidupan ]; then /etc/init.d/baidupan stop >/dev/null 2>&1; /etc/init.d/baidupan disable >/dev/null 2>&1; fi",
            timeout=6,
        )
        print(c_bold(c_green("\n[+] TAMAMLANDI! AX9000 Stabilite, Docker Korumasi ve kalici WAN Kalkani aktif.")))
        return True
    finally:
        ssh.close()


# --- [5] CANLI DURUM, ROM & GUVENLIK TANILAMA ---
def do_check_info(ip, root_pass=""):
    print("\n" + "=" * 70)
    print(c_bold("                  MODEM DURUM VE GUVENLIK KONTROLU"))
    print("=" * 70)
    if not validate_ipv4(ip):
        print(c_red(f"[HATA] Gecersiz IPv4 adresi: {ip}"))
        return

    ri = XiaomiRouterInfo(ip)
    if not ri.detect():
        print(c_red(f"[HATA] {ip} adresindeki modeme ulasilamadi."))
        return

    hw = ri.info.get("hardware", "Bilinmiyor")
    rom = ri.info.get("rom_version", "Bilinmiyor")
    cc = ri.info.get("countrycode", "Bilinmiyor")
    lang = ri.info.get("language", "Bilinmiyor")

    print(f"Modem Modeli       : {c_green(hw)}")
    print(f"Yazilim Surumu     : {c_green(rom)}")
    print(f"Aktif Bolge Kodu   : {c_green(cc) if cc == 'CN' else c_yellow(cc)}  (Dil: {lang})")

    p80 = test_port(ip, 80)
    p22 = test_port(ip, 22)
    p23 = test_port(ip, 23)

    print(f"Web Portu (80)     : {c_green('ACIK') if p80 else c_red('KAPALI')}")
    print(f"SSH Portu (22)     : {c_green('ACIK') if p22 else c_yellow('KAPALI')}")
    print(f"Telnet Portu (23)  : {c_red('ACIK (RISK - [2] ile kapatin!)') if p23 else c_green('KAPALI (Guvenli)')}")

    if p22 and root_pass:
        ssh, err = connect_ssh_session(ip, root_pass)
        if not ssh:
            print(c_yellow(f"[!] Derin SSH kontrolu atlandi: {err}"))
            return
        try:
            diag, _ = ssh.exec_cmd(
                "echo ATF=$(nvram get atf); "
                "echo BOOT_WAIT=$(nvram get boot_wait); "
                "echo TELNET_EN=$(nvram get telnet_en); "
                "echo BDATA_CC=$(bdata get CountryCode 2>/dev/null); "
                "echo API=$(uci -q get miwifi.server.API); "
                "echo RMEM=$(cat /proc/sys/net/core/rmem_max 2>/dev/null); "
                "grep -q '/etc/firewall.user' /etc/config/firewall 2>/dev/null && echo FW_INC=/etc/firewall.user || echo FW_INC=YOK; "
                "grep -q 'AX9000 v2.0 TURBO' /etc/rc.local 2>/dev/null && echo TURBO=AKTIF || echo TURBO=PASIF; "
                "grep -q 'Blocked mi_docker wipe' /usr/sbin/mi_docker_disk_manage.sh /etc/init.d/mi_docker 2>/dev/null && echo WIPE_GUARD=AKTIF || echo WIPE_GUARD=PASIF; "
                "grep -Eq '^[[:space:]]*[^#].*ssh_patch\\.sh' /etc/crontabs/root 2>/dev/null && echo LEGACY_CRON=VAR || echo LEGACY_CRON=YOK",
                timeout=8,
            )
            vals = {}
            for line in diag.splitlines():
                if "=" in line:
                    k, v = line.strip().split("=", 1)
                    vals[k.strip()] = v.strip()
            if vals:
                print("-" * 70)
                print(c_bold("  Derin Sistem & Guvenlik Ozeti (SSH):"))
                print(f"  Bootloader       : atf={c_green(vals.get('ATF','?'))} | boot_wait={c_green(vals.get('BOOT_WAIT','?'))}")
                b_cc = vals.get("BDATA_CC", "?")
                print(f"  Donanim BData    : CountryCode={c_green(b_cc) if b_cc == 'CN' else c_yellow(b_cc)}")
                print(f"  MiWiFi Bulut API : {vals.get('API', '?')}")
                print(f"  v2.0 Ag Turbo    : {c_green(vals.get('TURBO','?'))} (rmem_max={vals.get('RMEM','?')})")
                print(f"  Docker Wipe Kor. : {c_green(vals.get('WIPE_GUARD','?'))}")
                fw_inc = vals.get("FW_INC", "YOK")
                print(f"  WAN Kalkan Inc.  : {c_green(fw_inc) if fw_inc == '/etc/firewall.user' else c_red('BAGLI DEGIL ([4] calistirin)')}")
                lc = vals.get("LEGACY_CRON", "YOK")
                print(f"  Eski 1dk Cron    : {c_red('VAR ([2] ile temizleyin!)') if lc == 'VAR' else c_green('YOK (Temiz)')}")
        finally:
            ssh.close()


# --- ANA MENU ---
def main():
    while True:
        print("\n" + "=" * 70)
        print(c_bold(c_cyan(f"   XIAOMI AX9000 (RA70) GLOBAL -> CIN DEV 1.0.140 ARACI v{VERSION}")))
        print(c_bold("   Sifreli SSH | SHA-256 | Cift Yuva | Sifir Kilitlenme | WAN Kalkani"))
        print("=" * 70)
        print("  [1] Modemi Cin Gelistirici (1.0.140 Dev) Surumune Yukselt (SSH)")
        print("  [2] Guclu Root SSH Sifresi + Acilis Kaliciligi + Telnet Kapatma")
        print("  [3] Saf CN + Mi Home Onarimi & Kalici Donanim BData (EU -> CN)")
        print("  [4] Docker Wipe Korumasi, USB 3.0 & 4 MB TCP Turbo + Kalici WAN Kalkani")
        print("  [5] Modem Durumu, Bolge Kodu ve Guvenlik Kontrolu")
        print("  [0] Cikis")
        print("=" * 70)

        secim = input(c_bold("Lutfen bir islem secin [0-5]: ")).strip()
        if secim == "0":
            print("\nCikis yapiliyor...")
            break
        elif secim in ("1", "2", "3", "4"):
            ip = input("\nModem IP adresi [Varsayilan: 192.168.31.1]: ").strip() or "192.168.31.1"
            if not validate_ipv4(ip):
                print(c_red(f"[!] Gecersiz IPv4 adresi: {ip}"))
                continue
            rpwd = getpass.getpass("Modem Root SSH Sifresi: ")
            if not rpwd:
                print(c_red("[!] Root SSH sifresi bos birakilamaz!"))
                continue
            if secim == "1":
                do_flash_process(ip, rpwd)
            elif secim == "2":
                do_setup_ssh(ip, rpwd)
            elif secim == "3":
                do_pure_cn_conversion(ip, rpwd)
            elif secim == "4":
                do_ax9000_optimizer(ip, rpwd)
            input("\nMenuye donmek icin Enter'a basin...")
        elif secim == "5":
            ip = input("\nModem IP adresi [Varsayilan: 192.168.31.1]: ").strip() or "192.168.31.1"
            rpwd = getpass.getpass("Derin kontrol icin Root SSH Sifresi (istege bagli, bos gecilebilir): ")
            do_check_info(ip, rpwd)
            input("\nMenuye donmek icin Enter'a basin...")
        else:
            print(c_red("\nGecersiz secim, lutfen tekrar deneyin."))


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        sys.exit(0)
    except Exception as e:
        print(c_red(f"\nBeklenmeyen bir hata olustu: {e}"))
        try:
            input("\nKapatmak icin Enter'a basin...")
        except Exception:
            pass
