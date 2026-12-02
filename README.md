# Xiaomi AX9000 (RA70) Global to China ROM (China Developer 1.0.140) — One-Click Migration Tool (v2.0)
### Open-Source (MIT) Standalone Utility for Global → China Developer 1.0.140 • Qualcomm Secure Boot (`atf=1`) • Pure CN + Xiaomi Home Fix & Hardware `bdata` (`EU → CN`) • Docker SSD Wipe Protection & 4 MB TCP Turbo

[English](#english) | [Türkçe](#türkçe)

---

<a name="english"></a>
## English (EN)

> **Convert Xiaomi Router AX9000 Global / International (EU) to Official China Developer Firmware (1.0.140) — and turn it into a 100% Pure CN, Xiaomi Home-ready, rock-solid Docker & 1000 mW Wi-Fi powerhouse in One Click.**
>
> For years, Global **Xiaomi AX9000 (Model: RA70)** owners who tried flashing China ROMs ran into Qualcomm Secure Boot (RSA-2048 MBN signature verification in U-Boot), causing the router to halt on a solid orange LED. Even after switching to China firmware, leftover `EU` hardware `bdata`, stuck MiWiFi cloud endpoints, Xiaomi Home *"Network connection error"*, and the notorious stock `mi_docker` USB wipe bug plagued daily use. **v2.0** solves all of them cleanly — without modifying a single primary bootloader partition.

---

### What's New in v2.0
- **`[3]` Pure CN + Xiaomi Home (Mi Home) Fix & Permanent Hardware `bdata` (`EU → CN`):**
  - Cleans all leftover EU/RU cloud configs (`miwifi`, `miwifi_host_mapping`, `server_mapping`, `wifishare`), resets stuck half-bound `/etc/config/bind` state that causes Xiaomi Home *"Network connection error"*, enables `PRIVACY='1'`, adds `miwifi.com` to `/etc/hosts`, sets `iw reg set CN` + `txpwr='max'` across all 4 radios (`wifi0`–`wifi3`), and restarts Xiaomi discovery/MQTT sync services.
  - Safely backs up raw hardware `bdata` (`/data/bdata_backup_original.bin` + PC text backup in `Yedekler/`), temporarily unlocks `bdata` via `crash`, commits `CountryCode=CN` with valid CRC32 while preserving `boot_wait=on`, `atf=1`, `ssh_en=1`, `telnet_en=1`, `uart_en=1`, verifies raw `/dev/mtd18`, and re-locks `bdata` automatically.
- **`[4]` AX9000 Stability, Docker USB Wipe Protection, 4 MB TCP Turbo & WAN Firewall Shield:**
  - **Fixes Xiaomi `mi_docker` USB SSD Wipe Bug:** Backs up and patches `/usr/sbin/mi_docker_disk_manage.sh` & `/etc/init.d/mi_docker` so USB hotplug/reboot glitches can never wipe your Docker disk.
  - **USB 3.0 SSD Stability + 1 GB RAM Protection:** Persists `noop` scheduler, `max_sectors_kb=32`, `nr_requests=8`, and `vm.dirty_*` tuning in `/etc/rc.local` to stop USB 3.0 enclosure disconnects under heavy Docker/Torrent I/O.
  - **4 MB TCP / Network Turbo:** Persists `rmem_max=4194304`, `wmem_max=4194304`, `tcp_rmem/wmem`, `netdev_max_backlog=2000`, and `tcp_fastopen=3` in `/etc/rc.local`.
  - **Persistent `DOCKER-USER` WAN Shield:** Automatically protects published Docker container ports against unsolicited WAN (`eth4`) inbound traffic via `/etc/firewall.user`, and disables unused China-only `baidupan`.
- **`[5]` Upgraded Deep Status & Region Diagnostics:** Displays hardware model, active ROM, live `CountryCode` & Web UI language, open ports, plus live `atf`, `boot_wait`, hardware `bdata CountryCode`, MiWiFi API endpoint, Turbo status, and Docker Wipe Protection status.

---

### Global Firmware vs. China Developer 1.0.140 Comparison

| Feature | Global / EU Firmware (`3.0.40_INT`) | China Developer (`1.0.140 Dev` + v2.0) |
| :--- | :--- | :--- |
| **Wi-Fi TX Power** | Capped by EU / ETSI limits (~20–23 dBm) | Full Qualcomm hardware power up to **30 dBm (1000 mW)** (`CountryCode=CN`) |
| **5.2 GHz (5G Game, Ch 36–64)** | Restricted channels / power | Full **160 MHz** channel width (**4804 Mbps**) |
| **5.8 GHz (UNII-3, Ch 149–165)** | Restricted power | Full **80 MHz** channel width (**2402 Mbps**) at 30 dBm |
| **Native Docker Engine** | ❌ Not available | ✅ Official built-in Docker + **USB SSD Wipe Protection & WAN Shield** |
| **Xiaomi Home (Mi Home)** | EU server only | ✅ Full **Chinese Mainland** pairing (`Pure CN` cloud + `bdata=CN`) |
| **Permanent Root SSH** | ❌ Locked | ✅ One-click Dropbear SSH (Port 22) persistence |
| **China Xiaomi Mesh** | ❌ Incompatible | ✅ Full Xiaomi Mesh compatibility with CN routers |

---

### Hardware Safety & Anti-Brick Architecture

1. **Never Touches Primary Bootloaders:** `0:SBL1`, `0:APPSBL` (U-Boot), `0:CDT`, and `0:MIBIB` remain 100% untouched.
2. **Official U-Boot Bypass (`atf=1`):** Sets `nvram set atf=1` and `boot_wait=on`, allowing stock U-Boot to boot official China Developer 1.0.140 cleanly without modifying bootloader partitions.
3. **Dual-Boot Partition Isolation:** Leaves the active rootfs slot untouched and flashes exclusively to the idle slot (`mtd21` / `mtd22`).
4. **Strict Hardware Model Check:** Validates `/proc/xiaoqiang/model` against exact regex `^RA70$`.
5. **Automated Backups:** Saves timestamped `NVRAM` & `BData` backups to `Yedekler/` on your PC plus raw `/data/bdata_backup_original.bin` on the router before modifying `bdata`.
6. **Post-Flash NAND Read-Back Verification:** Checks `ubiformat` exit code (`$? == 0`), attaches MTD via `ubiattach`, verifies `kernel` + `ubi_rootfs` via `ubinfo`, and only switches the boot flag if verification passes.

---

### Quick Start (Usage)
1. Connect your Windows 10/11 PC to the AX9000 via **Ethernet LAN cable** (recommended) or Wi-Fi (`192.168.31.1`).
2. Download **`AX9000_Cin_Dev_Gecis_Araci.exe`** from [Releases](https://github.com/Leekin2/AX9000-China-Dev/releases) (embeds the official 44 MB `root_1.0.140.ubi` — MD5 `dabb7639c015e4e93457e9e193315a27`).
3. **Step 1 (`[1]`):** Flash China Developer `1.0.140`, wait 2–3 minutes until LEDs turn steady blue, then complete the quick Wi-Fi setup at `http://192.168.31.1`.
4. **Step 2 (`[2]`):** Enable permanent Root SSH (remember to change the default root password with `passwd`).
5. **Step 3 (`[3]`):** Run **Pure CN + Xiaomi Home Fix & Permanent `bdata` (`EU → CN`)** so your router behaves as a native CN unit and pairs smoothly with Xiaomi Home (**Region: Chinese Mainland**, disable phone VPN temporarily during pairing).
6. **Step 4 (`[4]`):** Apply **Docker USB Wipe Protection, USB 3.0 & 4 MB TCP Turbo + WAN Firewall Shield** for rock-solid 24/7 operation.

> **IMPORTANT:** Never accept OTA firmware update prompts inside Xiaomi Home! Stay on `1.0.140 Dev` to keep Docker, SSH, and `atf=1` intact.

---

### Running from Python Source
```bash
pip install -r requirements.txt
# Place root_1.0.140.ubi next to ax9000_flash_tool.py
python ax9000_flash_tool.py
```

---

<a name="türkçe"></a>
## Türkçe (TR)

> **Xiaomi Router AX9000 (Model: RA70) Global'den Çin Geliştirici ROM'una (1.0.140 Develop) Tek Tıkla Geçiş, Saf CN + Xiaomi Home Onarımı, Kalıcı BData (`EU → CN`) ve 7/24 Docker/Ağ Turbo Aracı (v2.0).**
>
> Yıllardır Global **Xiaomi AX9000 (RA70)** cihazını Çin yazılımına geçirmek isteyen kullanıcılar, U-Boot içindeki **Qualcomm Secure Boot (RSA-2048)** imzasına takılıp sabit turuncu ışık sorunu yaşıyordu. Geçiş sonrasında ise donanımda kalan `EU` bölge kodu (`bdata`), Xiaomi Home *"Ağ bağlantı hatası"* ve Xiaomi'nin stok `mi_docker` USB disk silme hatası kullanıcıları zorluyordu. **v2.0** sürümü, ön yükleyiciye (bootloader) hiç dokunmadan tüm bu sorunları tek araçta kalıcı olarak çözer.

---

### v2.0 Yenilikleri (Gerçek Kullanımda Doğrulanan İyileştirmeler)
- **`[3]` Saf CN + Xiaomi Home (Mi Home) Onarımı & Kalıcı Donanım BData (`EU → CN`):**
  - Yazılımda kalan tüm EU/RU bulut kayıtlarını (`miwifi`, `miwifi_host_mapping`, `server_mapping`, `wifishare`) Saf CN (`api.miwifi.com`) yapar; Xiaomi Home'da *"Ağ bağlantı hatası"* üreten yarım kalmış `/etc/config/bind` kilidini temizler, `PRIVACY='1'` açar, `/etc/hosts` kaydını ekler, tüm 4 radyoyu (`wifi0`–`wifi3`) + çekirdek regülasyonunu (`iw reg set CN`) tam güce çeker ve Mi Home servislerini yeniden başlatır.
  - Ham donanım `bdata` bölümünü önce yedekler (`/data/bdata_backup_original.bin` + PC `Yedekler/` klasörü), `crash` ile geçici yazma izni açıp CRC32 doğrulamalı `CountryCode=CN` yazar (`boot_wait=on`, `atf=1`, `ssh_en=1`, `telnet_en=1`, `uart_en=1` korunur), ham `/dev/mtd18` üzerinden doğrular ve `bdata` korumasını geri kilitler.
- **`[4]` AX9000 Stabilite, Docker USB Silme Koruması, 4 MB TCP Turbo & WAN Kalkanı:**
  - **Xiaomi `mi_docker` USB SSD Silme Hatası (Wipe Bug) Yaması:** `/usr/sbin/mi_docker_disk_manage.sh` ve `/etc/init.d/mi_docker` dosyalarının `.bak_orig` yedeğini alır ve USB kopma/reboot anında tüm Docker diskinizi silebilen `rm -rf` satırlarını güvenli log uyarısına çevirir.
  - **USB 3.0 SSD Kararlılığı & 1 GB RAM Koruması:** Harici USB 3.0 SSD kutularında (Orico/JMicron/ASMedia) yoğun Docker/Torrent trafiğinde disk kopmasını önlemek için `/etc/rc.local` içine kalıcı `noop`, `max_sectors_kb=32`, `nr_requests=8` ve `vm.dirty_*` ayarlarını ekler.
  - **4 MB TCP / Ağ Turbo:** `/etc/rc.local` içine kalıcı `rmem_max/wmem_max=4194304`, `tcp_rmem/wmem`, `netdev_max_backlog=2000` ve `tcp_fastopen=3` ayarlarını uygular.
  - **Kalıcı `DOCKER-USER` WAN Güvenlik Kalkanı:** `/etc/firewall.user` üzerinden Docker portlarına WAN (`eth4`) yönünden izinsiz erişimi engeller ve gereksiz Çin `baidupan` servisini kapatır.
- **`[5]` Gelişmiş Canlı Durum & Sistem Kontrolü:** Model, ROM sürümü, aktif bölge/dil ve açık portların yanında canlı `atf`, `boot_wait`, donanım `bdata CountryCode`, MiWiFi API, Turbo ve Docker Wipe Koruma durumlarını tek ekranda gösterir.

---

### Global Sürüm vs. Çin Geliştirici 1.0.140 + v2.0 Karşılaştırması

| Özellik | Global / Avrupa ROM (`3.0.40_INT`) | Çin Geliştirici ROM (`1.0.140 Dev` + v2.0) |
| :--- | :--- | :--- |
| **Wi-Fi Sinyal Gücü (TX)** | Avrupa CE / ETSI kısıtlamalı (~20–23 dBm) | Tam donanım gücü **30 dBm (1000 mW)** (`CountryCode=CN`) |
| **5.2 GHz (5G Game, Kanal 36–64)** | Kısıtlı güç / kanal | Tam **160 MHz** kanal genişliği (**4804 Mbps**) |
| **5.8 GHz (UNII-3, Kanal 149–165)** | Kısıtlı güç | Tam **80 MHz** kanal genişliği (**2402 Mbps**, 30 dBm) |
| **Resmi Dahili Docker** | ❌ Yok | ✅ Resmi Docker + **USB SSD Silme Koruması & WAN Kalkanı** |
| **Xiaomi Home (Mi Home)** | Sadece EU sunucusu | ✅ Tam **Çin Anakarası** eşleştirmesi (`Saf CN` + `bdata=CN`) |
| **Kalıcı Root SSH** | ❌ Kilitli | ✅ Tek tıkla kalıcı Dropbear SSH (Port 22) |
| **Çin Xiaomi Mesh** | ❌ Uyumsuz | ✅ Çin Xiaomi yönlendiricileriyle tam Mesh uyumu |

---

### Donanım Güvenliği ve Anti-Brick Mimarisi

* **Ana Ön Yükleyicilere (Bootloader) Asla Dokunulmaz:** `0:SBL1`, `0:APPSBL` (U-Boot), `0:CDT` ve `0:MIBIB` bölümlerine hiçbir yazma işlemi yapılmaz.
* **Qualcomm Secure Boot Baypası (`atf=1`):** Global AX9000'in stok U-Boot ön yükleyicisindeki `atf=1` ve `boot_wait=on` parametreleriyle bootloader değiştirmeden güvenli açılış sağlar.
* **Çift Yuva (Dual-Boot) Yalıtımı:** Aktif çalışan rootfs yuvasına dokunmaz; yalnızca boşta duran 2. yuvaya (`mtd21` / `mtd22`) yazar.
* **Sıkı Donanım Doğrulaması:** `/proc/xiaoqiang/model` çıktısını tam `^RA70$` regex'iyle doğrular.
* **Otomatik Yedekleme & NAND Geri Okuma:** Yazma öncesi `NVRAM` ve `BData` yedeklerini bilgisayarınızdaki `Yedekler/` klasörüne ve modem `/data/` bölümüne kaydeder; `ubiformat` sonrası `ubiattach` + `ubinfo` doğrulaması geçilmezse açılış yuvası bayrağını **asla değiştirmez**.

---

### Adım Adım Kullanım
1. Bilgisayarı AX9000 modeme **Ethernet kablosu** (önerilen) veya Wi-Fi ile bağlayın (`192.168.31.1`).
2. [Releases](https://github.com/Leekin2/AX9000-China-Dev/releases) bölümünden **`AX9000_Cin_Dev_Gecis_Araci.exe`** dosyasını indirin (resmi 44 MB `root_1.0.140.ubi` içine gömülüdür).
3. **`[1]` Çin Dev 1.0.140 Geçişi:** Modemi 1.0.140 sürümüne yükseltin, ön LED sabit maviye dönünce `http://192.168.31.1` üzerinden ilk Wi-Fi kurulumunu yapın (Chrome/Edge ile sağ tıklayıp *Türkçe diline çevir* kullanabilirsiniz).
4. **`[2]` Kalıcı Root SSH:** Root SSH ve Telnet erişimini açın (ardından `passwd` komutuyla güçlü bir şifre belirlemeniz önerilir).
5. **`[3]` Saf CN + Xiaomi Home & Kalıcı BData (`EU → CN`):** Tüm EU kalıntılarını temizleyin ve donanım `bdata` bölümünü `CN` yapın. Xiaomi Home uygulamasında **Bölge: Çin Anakarası** seçin, eşleştirme sırasında telefondaki **VPN / Tailscale / Özel DNS**'i geçici olarak kapatın.
6. **`[4]` Docker Wipe Koruması, USB 3.0 & 4 MB TCP Turbo + WAN Kalkanı:** 7/24 kararlı USB SSD, hızlı ağ ve güvenli Docker için tek tıkla optimizasyon paketini kurun.

> **ÖNEMLİ UYARI:** Xiaomi Home uygulaması *"Sistem güncellemesi var"* uyarısı gösterirse **ASLA güncelleme yapmayın!** `1.0.140 Dev` sürümü SSH, Docker ve `atf=1` için en kararlı sürümdür.

---

### Sorumluluk Reddi & Lisans (Disclaimer & License)
Bu yazılım araştırma ve topluluk paylaşımı amacıyla **MIT Lisansı** altında açık kaynak olarak sunulmuştur. Çok katmanlı güvenlik denetimleri barındırmasına rağmen, yazılımın kullanımından doğabilecek her türlü sorumluluk kullanıcıya aittir.

---
**Anahtar Kelimeler / Keywords:** `Xiaomi AX9000 Global to China ROM`, `Xiaomi AX9000 Globalden Çin ROMuna Geçiş`, `RA70 China Developer 1.0.140`, `AX9000 Xiaomi Home Fix`, `AX9000 BData EU to CN`, `AX9000 Qualcomm Secure Boot atf=1`, `AX9000 Docker Wipe Fix`, `AX9000 1000mW 30dBm`, `AX9000 SSH Unlock`
