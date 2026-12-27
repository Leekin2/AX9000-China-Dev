# Xiaomi AX9000 (RA70) Global → China Developer 1.0.140 Geçiş & Güvenlik Aracı (v2.2)

### Sıfır Kutudan Çıkan Stok Global AX9000 İçin A'dan Z'ye Kurulum, Saf CN + Xiaomi Home Onarımı, Kalıcı Donanım `bdata` (`EU → CN`) ve 7/24 Docker/WAN Kalkanı

> **[Türkçe (TR) — Sıfırdan A'dan Z'ye Kurulum Rehberi](#türkçe)** | **[English (EN) — Zero-to-Hero Step-by-Step Guide](#english)**

[![GitHub Sponsors](https://img.shields.io/badge/GitHub_Sponsors-EA4AAA?logo=githubsponsors&logoColor=white)](https://github.com/sponsors/Leekin2)
[![Buy Me a Coffee](https://img.shields.io/badge/Buy_Me_a_Coffee-FFDD00?logo=buymeacoffee&logoColor=black)](https://buymeacoffee.com/leekin)

---

<a name="türkçe"></a>
## Türkçe (TR) — A'dan Z'ye Sıfırdan Kurulum Rehberi

> **Bu rehber, daha önce hiç SSH, terminal veya modem yazılımı ile uğraşmamış birinin bile sıfır kutudan çıkardığı Global Xiaomi AX9000 (Model: `RA70`) modemini tek bir hata yapmadan Çin Geliştirici (`1.0.140 Dev`) sürümüne geçirebilmesi için en ince ayrıntısına kadar hazırlanmıştır.**

---

### 1. Bu Araç Ne İşe Yarar? (Global vs. Çin Geliştirici `1.0.140` Farkı)

Avrupa / Türkiye (Global) AX9000 modemler fabrikasyon olarak düşük Wi-Fi sinyal gücüne kısıtlıdır, yerleşik Docker içermez ve SSH kilitlidir. Çin Geliştirici **`1.0.140 Dev`** sürümüne geçip bu araçla yapılandırdığınızda cihazın gerçek Qualcomm donanım gücü tamamen açılır:

| Özellik | Stok Global / Avrupa ROM (`3.0.40_INT`) | Çin Geliştirici (`1.0.140 Dev` + `v2.2`) |
| :--- | :--- | :--- |
| **Wi-Fi Sinyal Gücü (TX)** | AB / ETSI kısıtlı (~20–23 dBm) | Tam donanım gücü **30 dBm (1000 mW)** (`CountryCode=CN`) |
| **5.2 GHz (5G Game, Kanal 36–64)** | Kısıtlı güç / kanal | Tam **160 MHz** kanal genişliği (**4804 Mbps**) |
| **5.8 GHz (UNII-3, Kanal 149–165)** | Kısıtlı güç | Tam **80 MHz** kanal genişliği (**2402 Mbps**, 30 dBm) |
| **Dahili Docker Motoru** | ❌ Yok | ✅ Resmi Docker + **USB SSD Silme Koruması & IPv4/IPv6 WAN Kalkanı** |
| **Xiaomi Home (Mi Home)** | Yalnızca EU sunucusu | ✅ Sorunsuz **Çin Anakarası** eşleştirmesi (`Saf CN` + `bdata=CN`) |
| **Root SSH Erişimi** | ❌ Kilitli | ✅ Şifreli Dropbear SSH (Port 22) kalıcı, şifresiz Telnet kapalı |
| **Çin Xiaomi Mesh** | ❌ Uyumsuz | ✅ Çin Xiaomi yönlendiricileriyle tam Mesh uyumu |

---

### 2. `v2.2` Sürümü Neden Önemli? (`v2.0` / `v2.1`'den Farkları)

Bu sürüm hem gerçek **AX9000 (`RA70`)** donanımında hem de **bağımsız bir topluluk kullanıcısının sıfır kutudan çıkan stok Global AX9000 cihazında** sıfır brick ve sıfır kilitlenmeyle bizzat kurularak doğrulanmıştır:
- **Açılışta Çift Dil Seçimi (`TR / EN`):** Program ilk açıldığında **`[1] Turkce (TR)` / `[2] English (EN)`** dil seçim ekranı gelir; tüm menüler, uyarılar, doğrulamalar ve durum çıktıları seçilen dilde gösterilir. Ana menüdeki **`[9]`** seçeneğiyle istediğiniz zaman dil değiştirebilirsiniz (router'a gönderilen tüm komutlar birebir aynıdır).
- **Şifreli SSH (Dropbear `v2017.75` Uyumlu):** Telnet yerine şifreli SSH kullanır; AX9000'in gömülü Dropbear sunucusu sadece `ssh-rsa` desteklediği için `paramiko>=3.4.0,<4.0.0` sabitlenmiştir.
- **Sıfır Kilitlenme, Sıfır `cfg_bak` Geri Yükleme & Sıfırdan Temiz İlk Kurulum Sihirbazı (`v2.2`):** Yeni yazdığı `1.0.140` rootfs bölümünü salt-okunur bağlayarak tertemiz Çin `/data/etc` + `/data/ini` hazırlar, `90_mount_bind_etc` (`mtd23/cfg_bak`) mekanizmasının eski Global ayarları geri yapıştırmasını engellerken `INITTED` anahtarını temiz bırakır (`XQSysUtil.getInitInfo()=false`, böylece tarayıcıda **sıfırdan temiz Çin ilk kurulum sihirbazı** açılır, eski şifre sormaz), `flag_init_root_pwd` kilidini temizler, eski Global ayarları `/data/etc_bak` altında saklar, `1.0.140`'ın `CHANNEL='release'` Dropbear kilidini yamar ve **mevcut root SSH şifrenizi korur**. Cihaz `1.0.140` ile açıldığında **Telnet kapalı, Şifreli SSH ilk saniyeden açık** gelir.
- **Gerçek Donanım Geri Okuması (`ubinfo -a` + `ubidetach -d 2`):** Flash sonrasında `ubidetach -d 2` + `ubiattach` + `ubinfo -a /dev/ubi2` ile `kernel` ve `ubi_rootfs` hacimlerini bizzat doğrulamadan açılış yuvasını kesinlikle değiştirmez.
- **Otomatik Yedek Port & Çift Taraf `SHA-256` & `HDR1`/`HDR2` `.bin` Ayıklama:** Yerel `8998` portu başka bir uygulama tarafından tutuluyorsa otomatik boş yerel porta geçer; hem bilgisayarınızda hem modemde `SHA-256` doğrular; donanım `bdata` yazımından önce ham `/dev/mtd18` yedeğini `SHA-256` doğrulamasıyla `Yedekler/` klasörüne indirir.
- **0-Saniye `DOCKER-USER` + PPPoE + IPv6 Güvenli WAN Kalkanı & Flash Ömrü Koruması:** Eski 1 dakikalık `ssh_patch.sh` cron'u kaldırıldı (açılışta 1 kez çalışan `/etc/rc.local` kalıcılığı); `DOCKER-USER` zinciri `dockerd`'den önce boot anında oluşturulup hem fiziksel WAN (`eth4`) hem **`pppoe-wan`** için kilitlenir; özel `AX9000_WAN6_IN`/`FWD` zincirleri ICMPv6 (NDP/RA) ve DHCPv6'yı bozmadan istenmeyen IPv6 WAN trafiğini keser ve `/etc/config/firewall` içine `family='any'` ile bağlanır; `mi_docker` yaması alt dosya temizliklerini bozmadan yalnızca kök USB silme komutunu engeller.
- **Şeffaf `.exe` Derleme & Güvenli Reboot:** Git deposunda kapalı `.exe` veya ROM dosyası tutulmaz; Windows `.exe` doğrudan [GitHub Actions](.github/workflows/build.yml) ile derlenip `SHA256SUMS.txt` ile yayınlanır; reboot anında erken kopan SSH oturumları hataya düşmeden güvenle beklenir.

---

### 3. Başlamadan Önce Hazırlık Listesi (Gerekli Olan Her Şey)

Başlamadan önce aşağıdaki 4 şeyin hazır olduğundan emin olun:

1. **Windows 10 / 11 Bilgisayar ve 1 Adet Ethernet (LAN) Kablosu**
   - Wi-Fi yerine **mutlaka Ethernet kablosu** kullanın (flash sırasında bağlantı kopmaması için).
   - İşlem boyunca modemin fişini çekmeyin ve bilgisayarı kapatmayın.
2. **Aracın Kendisi (`v2.2`)**
   - **En Kolay Yol (Hazır `.exe` — Python gerekmez):** [Releases](https://github.com/Leekin2/AX9000-China-Dev/releases) sayfasından `AX9000_Cin_Dev_Gecis_Araci.exe` (ve doğrulama için `SHA256SUMS.txt`) dosyasını indirin.
   - **Alternatif (Python ile kaynak koddan):** Aşağıdaki "Adım 2 — Seçenek B" bölümüne bakın.
3. **Resmi Xiaomi AX9000 Çin Geliştirici `1.0.140` Yazılım Dosyası** *(ikisi de kabul edilir, yalnızca BİRİ yeterlidir)*
   - **`miwifi_ra70_all_develop_1.0.140.bin`** *(Xiaomi'nin orijinal `.bin` dosyası — araç içindeki `root.ubi` bölümünü otomatik ayıklayıp doğrular)*, **VEYA**
   - **`root_1.0.140.ubi`** *(Doğrudan UBI bölümü)*
     - **Beklenen Boyut:** `44,040,192` bayt
     - **Beklenen SHA-256:** `3fcb6f0c45c5a9fae4fc5ce3f9562a4d608c7b83d6d4ce05bbcfb9009d5ef81c`
     - **Beklenen MD5:** `dabb7639c015e4e93457e9e193315a27`
   - *Not:* Xiaomi telif hakları gereği ROM dosyası bu deponun veya `.exe`'nin içine gömülü değildir. İndirdiğiniz `.bin` veya `.ubi` dosyasını aracın `.exe` (veya `.py`) dosyasıyla **birebir aynı klasöre** koymanız yeterlidir.
4. **Sıfır Global Modemde SSH Açmak İçin `xmir-patcher`** *(Yalnızca ilk kez SSH açarken 1 kere gerekir)*
   - Açık kaynak topluluk aracı: **[https://github.com/openwrt-xiaomi/xmir-patcher](https://github.com/openwrt-xiaomi/xmir-patcher)**

> **Önemli İpucu:** İşlem süresince bilgisayarınızda çalışan bir **VPN / WARP / Tailscale** varsa geçici olarak **kapatın** (yerel ağ `192.168.31.1` erişimini engelleyebilir).

---

### 4. Sıfır Kutudan Çıkan Global AX9000 İçin A'dan Z'ye Adım Adım Kurulum

#### ADIM 0 — Modemi Kutudan Çıkarın ve İlk Kurulumu Yapın
1. AX9000'in güç kablosunu prize takın ve açılmasını bekleyin (~1 dakika).
2. Bilgisayarınızla AX9000 arasındaki **Ethernet kablosunu** modemin arkasındaki **LAN** portlarından birine (1, 2, 3 veya 4 — *2.5G WAN portuna değil!*) takın.
3. Bilgisayarda Chrome veya Edge tarayıcısını açın ve adres çubuğuna **`http://192.168.31.1`** yazıp Enter'a basın.
4. Ekrandaki hızlı ilk kurulumu tamamlayın:
   - Bir Wi-Fi adı ve şifresi belirleyin.
   - Bir **Modem Yönetim (Web) Şifresi** belirleyin ve bunu **bir kenara not edin** (bir sonraki adımda gerekecek).
   - *Eğer modeminizde zaten kurulum yapılmışsa ve `http://192.168.31.1` açılıyorsa bu adımı atlayıp Adım 1'e geçin.*

---

#### ADIM 1 — Stok Global Modemde Yetkili SSH (Port 22) Erişimini Açın (Sadece 1 Kez)

Stok Global AX9000 modemlerde SSH fabrikasyon olarak kapalıdır. Güvenlik ve şeffaflık ilkeleri gereği bu araç kendi içinde gizli exploit barındırmaz; bunun yerine dünya çapında bilinen açık kaynak **[xmir-patcher](https://github.com/openwrt-xiaomi/xmir-patcher)** aracı ile 30 saniyede SSH açıyoruz:

1. Bilgisayarınızda Python kurulu değilse [python.org/downloads](https://www.python.org/downloads/) adresinden Python 3.11–3.13 indirin. Kurulum ekranının en altındaki **`[x] Add python.exe to PATH`** kutusunu **mutlaka işaretleyin**.
2. **[https://github.com/openwrt-xiaomi/xmir-patcher](https://github.com/openwrt-xiaomi/xmir-patcher)** adresine gidin → yeşil **`Code`** butonuna tıklayın → **`Download ZIP`** seçin.
3. İnen ZIP dosyasını örneğin `C:\xmir-patcher` klasörüne çıkartın.
4. Klasördeki **`run.bat`** dosyasına çift tıklayın (gerekli paketleri ilk açılışta kendi kurar).
5. Açılan siyah konsol menüsünde:
   - Modem IP'si `192.168.31.1` değilse önce **`1`** yazıp doğru IP'yi girin.
   - Menüden **`2`** (`Connect to device (install exploit)`) yazıp **Enter**'a basın.
   - Az önce belirlediğiniz **Modem Web Yönetim Şifresini** yazıp **Enter**'a basın.
   - Ekranda SSH bağlantısının açıldığı ve **`root` kullanıcı şifresinin** ne olduğu yazacaktır *(AX9000'de genellikle `root` olarak atanır veya ekranda gösterilir — bu şifreyi not edin!)*.
6. İşlem bitince `xmir-patcher` penceresini kapatabilirsiniz; artık ona ihtiyacınız kalmadı.

---

#### ADIM 2 — Klasörü Hazırlayın ve `v2.2` Aracını Çalıştırın

Bilgisayarınızda örneğin **`C:\AX9000`** adında temiz bir klasör açın ve iki dosyayı yan yana koyun:

```text
C:\AX9000\
 ├── AX9000_Cin_Dev_Gecis_Araci.exe        <-- GitHub Releases'tan indirdiğiniz v2.2 araç
 └── miwifi_ra70_all_develop_1.0.140.bin   <-- VEYA bunun yerine root_1.0.140.ubi
```

- **İsteğe Bağlı Doğrulama (PowerShell):** İndirdiğiniz `.exe`'nin GitHub Actions derlemesiyle birebir aynı olduğunu doğrulamak için klasörde PowerShell açıp şunu çalıştırabilirsiniz:
  ```powershell
  Get-FileHash .\AX9000_Cin_Dev_Gecis_Araci.exe -Algorithm SHA256
  ```
  Çıkan 64 karakterlik kod, Release sayfasındaki `SHA256SUMS.txt` ile birebir aynı olmalıdır.

- **Seçenek A — Hazır `.exe` ile Çalıştırma (Önerilen, En Kolay):**
  1. `AX9000_Cin_Dev_Gecis_Araci.exe` dosyasına **normal çift tıklayın** *(Yönetici olarak çalıştırmanız gerekmez)*.
  2. Windows SmartScreen *"Windows bilgisayarınızı korudu"* derse (açık kaynak kod imzasız olduğu için normaldir): **`Ek bilgi`** → **`Yine de çalıştır`** tıklayın.
  3. İlk açılan dil seçim ekranında **`1`** (`Turkce (TR)`) veya **`2`** (`English (EN)`) yazıp **Enter**'a basın *(sonradan ana menüdeki `[9]` ile değiştirilebilir)*.
- **Seçenek B — Python Kaynak Kodundan Çalıştırma:**
  ```bash
  git clone https://github.com/Leekin2/AX9000-China-Dev.git
  cd AX9000-China-Dev
  pip install -r requirements.txt
  # root_1.0.140.ubi veya miwifi_ra70_all_develop_1.0.140.bin dosyasini bu klasore kopyalayin
  python ax9000_flash_tool.py
  ```
  > **Not:** `requirements.txt` bilerek **`paramiko>=3.4.0,<4.0.0`** kurar. Çünkü AX9000 içindeki Dropbear `v2017.75` yalnızca `ssh-rsa` destekler (Paramiko 4.0+/5.0+ bu desteği kaldırdı).

> **Önemli Terminal İpucu:** Program sizden **`Modem Root SSH Sifresi:`** istediğinde şifreyi yazarken ekranda yıldız (`*`) veya harf **görünmez**. Bu bir hata değil, standart terminal güvenliğidir — şifrenizi doğru yazıp doğrudan **Enter**'a basın!

---

#### ADIM 3 — Menüdeki `[1]` İşlemi: Çin Geliştirici `1.0.140 Dev` Geçişi

Ana menü açıldığında:
1. **`1`** yazıp **Enter**'a basın.
2. `Modem IP adresi [Varsayilan: 192.168.31.1]:` sorusunda modem IP'niz `192.168.31.1` ise **hiçbir şey yazmadan doğrudan Enter**'a basın.
3. `Modem Root SSH Sifresi:` sorusunda Adım 1'de `xmir-patcher`'ın verdiği root SSH şifresini (genellikle `root`) yazıp **Enter**'a basın.
4. Araç önce `.bin` veya `.ubi` dosyanızın boyutunu (`44,040,192` bayt) ve `SHA-256` imzasını doğrular.
5. Uyarı ekranında **`E`** yazıp **Enter**'a basın.
6. *Eğer Windows Güvenlik Duvarı *"Özel ağlara erişime izin verilsin mi?"* diye pencere açarsa mutlaka **`Erişime izin ver`** tıklayın (araç 44 MB dosyayı yalnızca bilgisayarınızın yerel LAN IP'si ve `8998` portu üzerinden modeme aktarır).*
7. **Arkanıza yaslanın — araç şu 7 adımı otomatik yapar:**
   - Donanımın gerçekten `RA70` (AX9000) olduğunu doğrular.
   - `nvram`, `bdata` metin yedeklerini VE ham `/dev/mtd18` (`bdata`) ikili yedeğini `SHA-256` doğrulamasıyla bilgisayarınızdaki **`C:\AX9000\Yedekler\`** klasörüne indirir. *(Bu klasörü silmeyin, güvende saklayın!)*
   - Aktif çalıştığınız yuvaya dokunmadan **yalnızca boşta duran 2. yuvaya** `1.0.140` yazılımını yazar.
   - Yazdığı NAND belleği `ubiattach` + `ubinfo -a /dev/ubi2` ile donanımdan geri okuyarak `kernel` ve `ubi_rootfs` hacimlerini doğrular.
   - Yeni `1.0.140` sisteminden tertemiz Çin `/data/etc` hazırlar (eski Global ayarlar `/data/etc_bak`'ta saklanır, Global `dnsmasq` çökmesi engellenir, Dropbear kilidi yamanır ve **mevcut root SSH şifreniz korunur**).
   - `atf=1`, `boot_wait=on`, `ssh_en=1`, `telnet_en=0` yazar ve modemi yeniden başlatır.
8. **1–3 dakika bekleyin** (ön LED turuncu yanar, sonra **sabit maviye** döner). Araç ekranda **`[+] BASARILI! Modem Cin Gelistirici 1.0.140 Dev ile acildi!`** ve **`SSH (22): ACIK`** yazdığını gösterecektir.
9. **ŞİMDİ TARAYICIDAN İLK KURULUMU YAPIN (Çok Önemli!):**
   - Chrome veya Edge'de **gizli sekme** açıp doğrudan **`http://192.168.31.1`** adresine girin *(eski `/cgi-bin/luci/web` sekmesi şifre sorarsa stok temiz ilk şifre küçük harfle **`admin`**'dir — kesinlikle modeme Reset tuşuyla sıfırlama atmayın!)*.
   - Arayüz Çince açılacaktır → sayfanın boş bir yerine **sağ tıklayıp "Türkçe diline çevir"** seçin.
   - Yeni Wi-Fi adınızı, Wi-Fi şifrenizi ve **yeni Web Yönetim Şifrenizi** belirleyip kurulumu bitirin (~30 saniye).

---

#### ADIM 4 — Menüdeki `[2]` İşlemi: Güçlü Root SSH Şifresi & Telnet Kapatma

1. Araçta Enter'a basıp ana menüye dönün, **`2`** yazıp **Enter**'a basın.
2. IP için **Enter**, mevcut Root SSH Şifresi için Adım 1'deki eski şifrenizi (örn. `root`) yazıp **Enter**'a basın.
3. *"Yeni guclu bir root SSH sifresi belirlemek istiyor musunuz?"* sorusunda **Enter**'a (veya **`E`**) basın.
4. En az **8 karakterlik** güçlü bir root SSH şifresi belirleyin (örn. harf + rakam + işaret; `root`, `admin`, `12345678` kabul edilmez) ve doğrulamak için ikinci kez yazın. **Bu yeni şifreyi mutlaka not edin!**
5. Araç otomatik olarak:
   - Yeni güçlü root şifrenizi tanımlar,
   - Varsa eski 1 dakikalık `ssh_patch.sh` cron'unu temizler,
   - Yalnızca modem açılışında 1 kez çalışan `/etc/rc.local` kalıcı SSH koruması kurar,
   - Şifresiz Telnet'i (Port 23) kalıcı olarak kapatır.

> **Hatırlatma:** Bundan sonraki `[3]`, `[4]` ve `[5]` adımlarında program **`Modem Root SSH Sifresi`** sorduğunda artık **az önce belirlediğiniz yeni güçlü şifreyi** gireceksiniz!

---

#### ADIM 5 — Menüdeki `[3]` İşlemi: Saf CN + Xiaomi Home Onarımı & Kalıcı Donanım `bdata` (`EU → CN`)

Bu adım modeminizi yazılım + donanım olarak **%100 Saf Çin (CN)** hâline getirir, 30 dBm (1000 mW) Wi-Fi çıkış gücünü açar ve Xiaomi Home (Mi Home) eşleştirme hatasını kökten çözer:

1. Ana menüde **`3`** yazıp **Enter**'a basın, IP için **Enter** ve **yeni Root SSH şifrenizi** girin.
2. Araç önce yazılımdaki tüm EU/RU bulut kayıtlarını Çin sunucularına (`api.miwifi.com`) geçirir, takılı `/etc/config/bind` kilidini temizler, `PRIVACY='1'` açar ve 4 Wi-Fi radyosunu `CN` + `max` güce alır.
3. Ardından donanım `bdata` bölümünün ham yedeğini `SHA-256` doğrulamasıyla tekrar bilgisayarınızdaki `Yedekler/` klasörüne indirir *(doğrulanamazsa donanıma kesinlikle dokunmaz!)*.
4. Ekranda *"Donanim bdata bolumunu kalici CountryCode=CN yapmak istiyor musunuz? [E/H]:"* sorusu gelir:
   - **`E`** yazıp **Enter**'a basın.
   - Modem **2 kez otomatik yeniden başlar** (~2 dakika toplam — bu sırada elektriği ve kabloyu kesmeyin!).
   - Bittiğinde ekranda **`[+] TAMAMLANDI! Modem donanim bdata dahil Saf CN olarak acildi!`** yazar.

##### Xiaomi Home (Mi Home) Telefon Eşleştirme Kontrol Listesi
1. Telefonunuzda **Xiaomi Home** uygulamasını açın → **Profil → Ayarlar → Bölge** kısmını **`Çin Anakarası (Chinese Mainland)`** yapın.
2. Eşleştirme sırasında telefonunuzdaki **VPN / Tailscale / AdGuard / Özel DNS** ayarlarını geçici olarak **kapatın**.
3. Telefonunuzu AX9000'in Wi-Fi ağına bağlayın, Xiaomi Home'da sağ üstteki **`+` → Cihaz Ekle** ile AX9000'i ekleyin.
4. **KRİTİK UYARI:** Xiaomi Home uygulaması *"Yeni yazılım / Sistem güncellemesi var"* uyarısı gösterirse **ASLA ONAYLAMAYIN!** Her zaman `1.0.140 Dev` sürümünde kalın (üst sürümler SSH, Docker ve `atf=1` yapısını bozar).

---

#### ADIM 6 — Menüdeki `[4]` İşlemi: Docker USB Silme Koruması, USB 3.0 & 4 MB TCP Turbo + Kalıcı WAN Kalkanı

1. Ana menüde **`4`** yazıp **Enter**'a basın, IP için **Enter** ve **yeni Root SSH şifrenizi** girin.
2. Araç saniyeler içinde şu 4 korumayı ve performans ayarını kalıcı olarak kurar:
   - **Xiaomi `mi_docker` USB Silme (Wipe) Koruması:** Harici USB 3.0 SSD taktığınızda kablo/reboot hatasında Xiaomi'nin tüm diskinizi silen bug'ını (`.bak_orig` yedekli, alt dosya temizliklerini bozmadan) engeller.
   - **USB 3.0 SSD & 4 MB TCP Ağ Turbo:** Disk kopmalarını önleyen kuyruk ayarları (`noop`/`none`, `max_sectors_kb=32`, `nr_requests=8`), RAM koruması ve 4 MB TCP tamponları `/etc/rc.local` içine yazılır.
   - **Kalıcı 0-Saniye IPv4 `DOCKER-USER` + PPPoE + IPv6 Güvenli WAN Kalkanı:** `/etc/firewall.user` + `/etc/config/firewall` (`family='any'`) üzerinden boot anında `dockerd`'den önce hazır olan, hem fiziksel WAN (`eth4`) hem `pppoe-wan` arayüzünü koruyan ve ICMPv6/DHCPv6'yı bozmayan kalkan kurulur.
   - Gereksiz Çin `baidupan` arka plan servisi kapatılır.

---

#### ADIM 7 — Menüdeki `[5]` İşlemi: Son Doğrulama (Her Şey Yeşil Mi?)

1. Ana menüde **`5`** yazıp **Enter**'a basın, IP için **Enter** ve **yeni Root SSH şifrenizi** girin.
2. Ekranda şu değerlerin hepsinin **YEŞİL** olduğunu görün:
   - **Modem Modeli:** `RA70`
   - **Yazılım Sürümü:** `1.0.140`
   - **Aktif Bölge Kodu:** `CN`
   - **SSH Portu (22):** `ACIK` | **Telnet Portu (23):** `KAPALI (Guvenli)`
   - **Bootloader:** `atf=1 | boot_wait=on`
   - **Donanım BData:** `CountryCode=CN`
   - **MiWiFi Bulut API:** `api.miwifi.com`
   - **v2.0 Ağ Turbo:** `AKTIF (rmem_max=4194304)`
   - **Docker Wipe Kor.:** `AKTIF`
   - **WAN Kalkan Inc.:** `/etc/firewall.user`
   - **Eski 1dk Cron:** `YOK (Temiz)`

**Tebrikler! Sıfır Global AX9000'iniz artık tamamen Saf Çin `1.0.140 Dev`, güvenli ve tam güçte hazır.**

---

### 5. Eski `v1.0` / `v2.0` / `v2.1` Kullanıcıları Ne Yapmalı?

Daha önce Çin `1.0.140` sürümüne zaten geçmişseniz **`[1]` adımını tekrar çalıştırmanıza GEREK YOKTUR!**
Yalnızca yeni **`v2.2`** aracını çalıştırıp sırayla:
1. **`[2]`** *(v1.0/v2.0 kullanıcıları: güçlü SSH şifresi + şifresiz Telnet kapatma + eski 1 dakikalık cron temizliği)*,
2. **`[4]`** *(0-saniye `DOCKER-USER` + `pppoe-wan` + ICMPv6/DHCPv6 güvenli IPv6 WAN kalkanı + güncel `mi_docker` yaması)*,
3. **`[5]`** *(son kontrol)* adımlarını 1 kez uygulamanız yeterlidir.

---

### 6. Sık Sorulan Sorular ve Sorun Giderme (SSS)

- **S: Şifre yazarken ekranda hiçbir harf veya yıldız görünmüyor, klavyem mi bozuk?**
  - **C:** Hayır! Terminalde şifre yazarken gizlilik için karakterler ekranda gösterilmez. Şifrenizi normal şekilde yazıp **Enter**'a basın.
- **S: `[1]` adımında *"Imaj modeme indirilemedi (8998)"* hatası alıyorum.**
  - **C:** Bilgisayarınızdaki **VPN'i kapatın**, Wi-Fi yerine **Ethernet kablosu** takın ve Windows Güvenlik Duvarı uyarısında **Özel Ağ (Private Network)** izni verin.
- **S: Python ile çalıştırırken *"Paramiko sürümü desteklemiyor / Incompatible ssh peer"* hatası veriyor.**
  - **C:** Hazır `.exe` kullanın veya terminalde `pip install "paramiko>=3.4.0,<4.0.0"` komutunu çalıştırın (Paramiko 4.0+/5.0+ AX9000'in `ssh-rsa` desteğini kaldırdı).
- **S: Web arayüzü (`192.168.31.1`) Çince açıldı, nasıl kullanacağım?**
  - **C:** Chrome veya Edge tarayıcısında sayfanın boş bir yerine sağ tıklayıp **"Türkçe diline çevir"** seçmeniz yeterlidir.
- **S: Xiaomi Home *"Ağ bağlantı hatası"* veriyor veya modemi görmüyor.**
  - **C:** `[3]` adımını tamamladığınızdan emin olun; Xiaomi Home bölge ayarını **Çin Anakarası** yapın ve eşleştirme sırasında telefondaki **VPN / Tailscale / Özel DNS**'i kapatın.
- **S: Elektrik kesilirse veya bir şey ters giderse modem çöp (brick) olur mu?**
  - **C:** Hayır! Araç ana ön yükleyicilere (`SBL1`, `APPSBL`, `CDT`, `MIBIB`, `TZ`) **asla dokunmaz**, `boot_wait=on` korur ve yalnızca boş 2. yuvaya yazar. Aşağıdaki 3 kurtarma yolu her zaman açıktır.

---

### 7. Yedekler, Geri Dönüş (Rollback) ve TFTP Kurtarma

1. **Otomatik Yedekler (`Yedekler/` klasörü):** İşlem öncesi `nvram_yedek_*.txt`, `bdata_yedek_*.txt` ve `SHA-256` doğrulamalı ham `bdata_ham_yedek_*.bin` PC'nize kaydedilir (modem içi kopya: `/data/bdata_backup_original.bin`).
2. **Çift Yuva (Dual-Boot) ile Eski Global ROM'a Geri Dönüş (SSH üzerinden):**
   ```sh
   nvram get flag_boot_rootfs   # 1 gorunuyorsa asagida 0, 0 gorunuyorsa 1 yazin
   nvram set flag_boot_rootfs=0
   nvram set flag_last_success=0
   nvram set flag_boot_success=1
   nvram commit && reboot
   ```
3. **Ham `bdata` Yedeğini Geri Yükleme (`CN → EU`):**
   - PC'deki `Yedekler/bdata_backup_original_*.bin` dosyasını modeme `/tmp/bdata_orig.bin` olarak kopyalayın (`scp -O`).
   - Modeme SSH ile girip çalıştırın:
     ```sh
     printf '\xA5\x5A\x00\x00' > /tmp/c.bin && mtd write /tmp/c.bin crash && sync && reboot
     ```
   - Açılınca tekrar SSH ile girip çalıştırın:
     ```sh
     mtd write /tmp/bdata_orig.bin bdata && mtd erase crash && sync && reboot
     ```
4. **Açılmama (Sabit/Yanıp Sönen Turuncu LED) Durumunda Resmi TFTP Kurtarma:**
   - Ana bootloader'lara dokunulmadığı ve `boot_wait=on` olduğu için resmi **Xiaomi MiWiFi Repair Tool** programını açın.
   - PC'nin Ethernet bağdaştırıcısına statik IP **`192.168.31.100`** (Alt ağ maskesi `255.255.255.0`) verin, Windows Güvenlik Duvarını geçici kapatın.
   - Repair Tool'da orijinal `.bin` yazılımını seçin, modemin fişini çekin → arkadaki **Reset** deliğine iğne ile basılı tutarken fişi takın → ön LED turuncu yanıp sönünce bırakın → kurtarma bitip mavi yanıp sönünce fişi çekip takın.

---

### 8. Güvenlik, RF Mevzuat Uyarısı ve Lisans
- **Sıfır dış trafik / Yönetici yetkisi gerekmez:** Araç yalnızca yerel ağdaki modeminizle konuşur; hiçbir sunucuya telemetri göndermez.
- **RF / Wi-Fi Çıkış Gücü Uyarısı:** `CountryCode=CN` ve `30 dBm (1000 mW)` değerleri Türkiye ve AB (ETSI) yasal EIRP sınırlarının üzerindedir; yerel mevzuata uyum sorumluluğu kullanıcıya aittir.
- **Lisans:** [MIT Lisansı](LICENSE) altında açık kaynaklıdır. Kullanımdan doğabilecek tüm sorumluluk kullanıcıya aittir.

---

### 9. Destek Ol

Bu araç ücretsizdir. İşinize yaradıysa bana destek olabilirsiniz, tamamen isteğe bağlıdır.

<a href="https://github.com/sponsors/Leekin2"><img src="https://img.shields.io/badge/Sponsor-EA4AAA?style=for-the-badge&logo=githubsponsors&logoColor=white" alt="Sponsor on GitHub" height="28"></a> <a href="https://buymeacoffee.com/leekin"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy Me a Coffee" height="28"></a>

---
---

<a name="english"></a>
## English (EN) — Zero-to-Hero Step-by-Step Guide

> **This guide is written so clearly that even if you have never used SSH or a terminal before, you can take a brand-new stock Global Xiaomi AX9000 (Model: `RA70`) straight out of the box and safely upgrade it to China Developer (`1.0.140 Dev`) with Pure CN + Xiaomi Home + Docker protection — step by step, zero guesswork.**

---

### 1. What Does This Tool Do? (Global vs. China Developer `1.0.140`)

Global / EU AX9000 routers ship with heavily capped Wi-Fi transmit power, no built-in Docker, and locked SSH. Moving to China Developer **`1.0.140 Dev`** with `v2.2` unlocks the router's full Qualcomm hardware capabilities safely:

| Feature | Stock Global / EU Firmware (`3.0.40_INT`) | China Developer (`1.0.140 Dev` + `v2.2`) |
| :--- | :--- | :--- |
| **Wi-Fi TX Power** | Capped by EU / ETSI limits (~20–23 dBm) | Full hardware power up to **30 dBm (1000 mW)** (`CountryCode=CN`) |
| **5.2 GHz (5G Game, Ch 36–64)** | Restricted channels / power | Full **160 MHz** channel width (**4804 Mbps**) |
| **5.8 GHz (UNII-3, Ch 149–165)** | Restricted power | Full **80 MHz** channel width (**2402 Mbps**, 30 dBm) |
| **Native Docker Engine** | ❌ Not available | ✅ Official built-in Docker + **USB SSD Wipe Protection & IPv4/IPv6 WAN Shield** |
| **Xiaomi Home (Mi Home)** | EU server only | ✅ Seamless **Chinese Mainland** pairing (`Pure CN` + `bdata=CN`) |
| **Root SSH Access** | ❌ Locked | ✅ Encrypted Dropbear SSH (Port 22) persistent, insecure Telnet disabled |
| **China Xiaomi Mesh** | ❌ Incompatible | ✅ Full Xiaomi Mesh compatibility with CN routers |

---

### 2. What's New & Fixed in `v2.2` (Compared to `v2.0` / `v2.1`)

Audited against live **AX9000 (`RA70`)** hardware and **independently verified on a brand-new stock Global AX9000 by a community tester** with zero brick and zero lockout:
- **Bilingual Startup Language Selector (`TR / EN`):** Prompts **`[1] Turkce (TR)` / `[2] English (EN)`** on launch; all menus, prompts, warnings, errors, and status output switch to the chosen language. Press **`[9]`** in the main menu to switch language anytime (router shell commands remain byte-for-byte identical).
- **Encrypted SSH Compatible with AX9000 Dropbear `v2017.75`:** Uses encrypted SSH instead of plaintext Telnet; pins `paramiko>=3.4.0,<4.0.0` because AX9000's built-in Dropbear only supports `ssh-rsa` (removed in Paramiko 4+/5+).
- **Zero-Lockout, Zero `cfg_bak` Overwrite & Clean First-Boot Setup Wizard (`v2.2`):** Mounts the freshly flashed `1.0.140` `ubi_rootfs` read-only via `ubiblock` to build a clean CN `/data/etc` + `/data/ini`, keeps `xiaoqiang` at `>=3` lines without setting `INITTED` (so `90_mount_bind_etc` never overwrites clean configs from old Global `mtd23/cfg_bak` AND `XQSysUtil.getInitInfo()` stays `false` for a **fresh out-of-box Chinese setup wizard**), clears `flag_init_root_pwd`, archives your old Global config to `/data/etc_bak`, patches Dropbear's `CHANNEL='release'` gate, and **preserves your existing root SSH password**. On first boot into `1.0.140`, **Telnet is OFF and encrypted SSH is already ON**.
- **Real Hardware NAND Read-Back (`ubinfo -a` + `ubidetach -d 2`):** Clears any stale `ubi2` handle and verifies both `kernel` and `ubi_rootfs` volumes via `ubiattach` + `ubinfo -a /dev/ubi2` before switching the active boot slot.
- **Auto Fallback LAN Port, Double-Sided `SHA-256` & `HDR1`/`HDR2` `.bin` Extraction:** Automatically falls back to a free local port if `8998` is already in use; verifies firmware `SHA-256` on both your PC and the router; downloads a `SHA-256`-verified raw `/dev/mtd18` (`bdata`) binary backup to `Yedekler/` on your PC before touching hardware `bdata`.
- **Zero-Window `DOCKER-USER` + PPPoE + IPv6-Safe WAN Shield & Zero Flash-Wear Cron:** Removes the legacy 1-minute `ssh_patch.sh` cron (boot-only `/etc/rc.local`); pre-creates `DOCKER-USER` at firewall boot before `dockerd` starts for both physical WAN (`eth4`) and **`pppoe-wan`**; uses dedicated `AX9000_WAN6_IN`/`FWD` chains that drop unsolicited IPv6 WAN traffic while keeping ICMPv6 (NDP/RA) and DHCPv6 intact; registers `/etc/firewall.user` with `family='any'`; patches only exact root `rm -rf $MI_DOCKER_PATH` lines without breaking sub-path cleanups.
- **Transparent `.exe` Builds & Safe Reboot Handling:** No opaque `.exe` or copyrighted ROMs in Git; Windows `.exe` is built publicly by [GitHub Actions](.github/workflows/build.yml) with `SHA256SUMS.txt`, and abrupt Dropbear disconnect on reboot is handled gracefully.

---

### 3. Before You Start — Checklist

Make sure you have these 4 things ready:

1. **A Windows 10 / 11 PC and 1 Ethernet (LAN) Cable**
   - Always use an **Ethernet cable** (not Wi-Fi) so the connection cannot drop mid-flash.
   - Never unplug the router or turn off your PC during flashing or reboots.
2. **This Tool (`v2.2`)**
   - **Easiest (Ready-to-Run `.exe` — No Python needed):** Download `AX9000_Cin_Dev_Gecis_Araci.exe` (and `SHA256SUMS.txt`) from [Releases](https://github.com/Leekin2/AX9000-China-Dev/releases).
   - **Alternative (Python source):** See Step 2 — Option B below.
3. **Official Xiaomi AX9000 China Developer `1.0.140` Firmware** *(you only need ONE of these two)*:
   - **`miwifi_ra70_all_develop_1.0.140.bin`** *(official Xiaomi `HDR1`/`HDR2` firmware image — the tool automatically extracts `root.ubi` and verifies its SHA-256)*, **OR**
   - **`root_1.0.140.ubi`** *(raw UBI payload)*
     - **Expected Size:** `44,040,192` bytes
     - **Expected SHA-256:** `3fcb6f0c45c5a9fae4fc5ce3f9562a4d608c7b83d6d4ce05bbcfb9009d5ef81c`
     - **Expected MD5:** `dabb7639c015e4e93457e9e193315a27`
   - *Note:* Because firmware is copyrighted by Xiaomi, it is NOT bundled in the repo or `.exe`. Just place the `.bin` or `.ubi` file in the **EXACT SAME folder** as the `.exe` (or `.py`).
4. **`xmir-patcher` for One-Time Stock Global SSH Unlock** *(only needed once on a locked Global router)*:
   - Open-source community tool: **[https://github.com/openwrt-xiaomi/xmir-patcher](https://github.com/openwrt-xiaomi/xmir-patcher)**

> **Quick Tip:** Temporarily **disable any VPN / WARP / Tailscale** on your PC while running the tool so local `192.168.31.1` routing works cleanly.

---

### 4. Step-by-Step Guide (Brand-New Stock Global AX9000 → China Dev `1.0.140`)

#### STEP 0 — Unbox & Complete Initial Router Setup
1. Plug the AX9000 into power and wait ~1 minute for it to boot.
2. Connect an **Ethernet cable** from your PC to any **LAN** port on the back of the AX9000 (ports 1–4, *NOT the 2.5G WAN port*).
3. Open Chrome or Edge and go to **`http://192.168.31.1`**.
4. Finish the quick first-time wizard:
   - Set a Wi-Fi name and password.
   - Set a **Router Web Admin Password** and **write it down** (you'll need it in Step 1).
   - *If your Global AX9000 is already set up and `http://192.168.31.1` opens normally, skip straight to Step 1.*

---

#### STEP 1 — Unlock Authorized SSH (Port 22) Once on Stock Global ROM

Stock Global AX9000 ships with SSH locked. For security and transparency, this tool intentionally contains **no exploit code**. Instead, unlock SSH in 30 seconds using the standard open-source **[xmir-patcher](https://github.com/openwrt-xiaomi/xmir-patcher)**:

1. If you don't have Python installed yet, download Python 3.11–3.13 from [python.org/downloads](https://www.python.org/downloads/) and **make sure to check `[x] Add python.exe to PATH`** during setup.
2. Open **[https://github.com/openwrt-xiaomi/xmir-patcher](https://github.com/openwrt-xiaomi/xmir-patcher)** → click the green **`Code`** button → **`Download ZIP`**.
3. Extract the ZIP to a folder such as `C:\xmir-patcher`.
4. Double-click **`run.bat`** (it installs its own dependencies automatically on first run).
5. In the `xmir-patcher` menu:
   - If your router IP isn't `192.168.31.1`, press **`1`** first to set it.
   - Type **`2`** (`Connect to device (install exploit)`) and press **Enter**.
   - Enter your **Router Web Admin Password** from Step 0 and press **Enter**.
   - Wait until it reports that SSH is enabled, and **note the `root` SSH password** shown on screen *(on AX9000 it is typically set to `root`)*.
6. Close `xmir-patcher`. You will never need it again!

---

#### STEP 2 — Prepare Your Folder & Launch `v2.2`

Create a clean folder such as **`C:\AX9000`** and place both files side by side:

```text
C:\AX9000\
 ├── AX9000_Cin_Dev_Gecis_Araci.exe        <-- v2.2 tool from GitHub Releases
 └── miwifi_ra70_all_develop_1.0.140.bin   <-- OR root_1.0.140.ubi instead
```

- **Optional Verification (PowerShell):** Verify the downloaded `.exe` matches the public GitHub Actions build in `SHA256SUMS.txt`:
  ```powershell
  Get-FileHash .\AX9000_Cin_Dev_Gecis_Araci.exe -Algorithm SHA256
  ```
- **Option A — Run Ready-Made `.exe` (Recommended, Easiest):**
  1. **Double-click** `AX9000_Cin_Dev_Gecis_Araci.exe` *(no Administrator elevation required)*.
  2. If Windows SmartScreen says *"Windows protected your PC"* (normal for unsigned open-source `.exe` files), click **`More info`** → **`Run anyway`**.
  3. On the startup language screen, type **`2`** (`English (EN)`) or **`1`** (`Turkce (TR)`) and press **Enter** *(you can switch anytime via `[9]` in the main menu)*.
- **Option B — Run from Python Source:**
  ```bash
  git clone https://github.com/Leekin2/AX9000-China-Dev.git
  cd AX9000-China-Dev
  pip install -r requirements.txt
  # Copy root_1.0.140.ubi or miwifi_ra70_all_develop_1.0.140.bin into this folder
  python ax9000_flash_tool.py
  ```
  > **Note:** `requirements.txt` intentionally pins **`paramiko>=3.4.0,<4.0.0`** because AX9000's built-in Dropbear `v2017.75` only supports `ssh-rsa` (removed in Paramiko 4.0+/5.0+).

> **Important Terminal Note:** When prompted for **`Router Root SSH Password:`** (or `Modem Root SSH Sifresi:` in TR), nothing (not even `*`) appears as you type. That is normal terminal password hiding — just type your password accurately and press **Enter**!

---

#### STEP 3 — Menu `[1]`: Flash China Developer `1.0.140 Dev`

1. Type **`1`** and press **Enter**.
2. At `Router IP address [Default: 192.168.31.1]:`, just press **Enter** if your router is at `192.168.31.1`.
3. At `Router Root SSH Password:`, enter the `root` SSH password from Step 1 (usually `root`) and press **Enter**.
4. The tool verifies your `.bin`/`.ubi` size (`44,040,192` bytes) and `SHA-256`.
5. At the confirmation prompt, type **`Y`** (or `E`) and press **Enter**.
6. *If Windows Firewall pops up asking to allow access on your **Private Network**, click **`Allow access`** — the tool opens a temporary local HTTP server ONLY on your PC's LAN IP (`port 8998`) so the router can pull the 44 MB firmware file.*
7. **Sit back — the tool automates all 7 safety stages:**
   - Verifies exact `RA70` (AX9000) hardware model.
   - Backs up `nvram` + `bdata` text files AND a `SHA-256`-verified raw `/dev/mtd18` (`bdata`) binary to **`C:\AX9000\Yedekler\`**. *(Keep this folder safe!)*
   - Flashes **only the idle rootfs slot** (never touches your running Global slot).
   - Performs hardware NAND read-back via `ubiattach` + `ubinfo -a /dev/ubi2` to confirm both `kernel` and `ubi_rootfs`.
   - Prepares a spotless CN `/data/etc` from the newly flashed `1.0.140` image (archives Global config to `/data/etc_bak`, prevents `dnsmasq` crashes, patches Dropbear's `release` gate, and **preserves your root SSH password**).
   - Writes `atf=1`, `boot_wait=on`, `ssh_en=1`, `telnet_en=0` and reboots the router.
8. **Wait 1–3 minutes** until the front LED turns **steady blue**. The console will confirm `1.0.140` via official `init_info` and `SSH (22): ACIK` (OPEN).
9. **NOW COMPLETE FIRST-TIME WEB SETUP (Important!):**
   - Open an **incognito/private window** in Chrome or Edge → go directly to **`http://192.168.31.1`** *(if a stale `/cgi-bin/luci/web` tab asks for a login password, the clean stock default is lowercase **`admin`** — do NOT press the hardware Reset button!)*.
   - The UI is in Chinese → **right-click anywhere → Translate to English**.
   - Set your Wi-Fi name, Wi-Fi password, and **new Web Admin Password** (~30 seconds).

---

#### STEP 4 — Menu `[2]`: Strong Root SSH Password & Disable Telnet

1. Press Enter to return to the menu, type **`2`**, and press **Enter**.
2. Press **Enter** for IP, then enter your current `root` SSH password from Step 1 (e.g. `root`).
3. When asked to set a strong new root SSH password, press **Enter** (or **`Y`**).
4. Enter a strong password (**at least 8 characters**, no weak defaults like `root`/`admin`/`12345678`) twice — **write it down!**
5. The tool updates your root password, removes any old 1-minute `ssh_patch.sh` cron, installs boot-only `/etc/rc.local` SSH persistence, and permanently disables Telnet (Port 23).

> **Remember:** For steps `[3]`, `[4]`, and `[5]`, enter **this new strong root SSH password** whenever prompted!

---

#### STEP 5 — Menu `[3]`: Pure CN + Xiaomi Home Fix & Permanent Hardware `bdata` (`EU → CN`)

This converts your router into a true 100% Pure CN unit, unlocks 30 dBm (1000 mW) Wi-Fi output, and fixes Xiaomi Home pairing:

1. Type **`3`** and press **Enter** → press **Enter** for IP → enter your **new strong Root SSH password**.
2. The tool cleans all leftover EU/RU cloud endpoints (`api.miwifi.com`), resets stuck `/etc/config/bind`, enables `PRIVACY='1'`, and sets all 4 Wi-Fi radios to `CN` + `max`.
3. It downloads and `SHA-256`-verifies your raw `bdata` backup to `Yedekler/` *(aborts automatically if verification fails)*.
4. When asked *"Do you want to set hardware bdata permanently to CountryCode=CN? [Y/N]:"*, type **`Y`** (or `E`) and press **Enter**.
5. The router will **reboot twice automatically** (~2 minutes total — do not unplug power or Ethernet!).

##### Xiaomi Home (Mi Home) Pairing Checklist
1. Open the **Xiaomi Home** app → **Profile → Settings → Region** → select **`Chinese Mainland`**.
2. Temporarily turn **OFF** any **VPN / Tailscale / AdGuard / Private DNS** on your phone during pairing.
3. Connect your phone to the AX9000 Wi-Fi, tap **`+` → Add Device**, and pair the router.
4. **CRITICAL WARNING:** If Xiaomi Home ever prompts *"Firmware update available"*, **NEVER ACCEPT IT!** Stay on `1.0.140 Dev` to keep SSH, Docker, and `atf=1` intact.

---

#### STEP 6 — Menu `[4]`: Docker USB Wipe Protection, USB 3.0 & 4 MB TCP Turbo + Persistent WAN Shield

1. Type **`4`** and press **Enter** → press **Enter** for IP → enter your **new strong Root SSH password**.
2. In seconds, the tool installs:
   - **Xiaomi `mi_docker` USB Wipe Fix:** Backs up (`.bak_orig`) and patches only exact root `rm -rf $MI_DOCKER_PATH` wipe lines so USB hiccups can never wipe your external SSD.
   - **USB 3.0 SSD Stability & 4 MB TCP Turbo:** Persists `noop`/`none`, `max_sectors_kb=32`, `nr_requests=8`, `vm.dirty_*`, and 4 MB TCP buffers in `/etc/rc.local`.
   - **Persistent Zero-Window IPv4 `DOCKER-USER` + PPPoE + IPv6-Safe WAN Shield:** Pre-creates `DOCKER-USER` before `dockerd` boots for both physical WAN (`eth4`) and `pppoe-wan`, protects IPv6 WAN without breaking ICMPv6/DHCPv6, wires `/etc/firewall.user` into `/etc/config/firewall` (`family='any'`), and disables unused `baidupan`.

---

#### STEP 7 — Menu `[5]`: Final Verification (Confirm Everything Is GREEN)

1. Type **`5`** and press **Enter** → press **Enter** for IP → enter your **new strong Root SSH password**.
2. Confirm every diagnostic line is **GREEN**:
   - Hardware `RA70`, Firmware `1.0.140`, Region `CN`, SSH `22` OPEN, Telnet `23` CLOSED, `atf=1 | boot_wait=on`, Hardware `bdata CountryCode=CN`, `api.miwifi.com`, Turbo `ACTIVE (4194304)`, Docker Wipe Guard `ACTIVE`, Firewall Include `/etc/firewall.user`, Legacy 1-min Cron `NONE (Clean)`.

**Done! Your brand-new Global AX9000 is now a hardened, full-power Pure CN `1.0.140 Dev` router.**

---

### 5. Upgrading from Old `v1.0` / `v2.0` / `v2.1`?

If you already migrated to China `1.0.140`, **do NOT re-run `[1]`**.
Simply launch `v2.2` and run **`[2]`** *(for `v1.0`/`v2.0` users: strong SSH password + disable Telnet + clean old 1-min cron)*, **`[4]`** *(zero-window `DOCKER-USER` + `pppoe-wan` + IPv6-safe WAN shield + exact `mi_docker` patch)*, and **`[5]`** *(audit)*.

---

### 6. FAQ & Troubleshooting

- **Q: Nothing shows up when I type my SSH password!**
  - **A:** That is normal terminal security (`getpass`). Just type your password accurately and press **Enter**.
- **Q: Step `[1]` says the router couldn't download the firmware from port `8998`.**
  - **A:** Disable any VPN on your PC, use an **Ethernet cable**, and allow the app through Windows Defender Firewall for **Private Networks**.
- **Q: Running from Python fails with `Incompatible ssh peer` / Paramiko error.**
  - **A:** Use the prebuilt `.exe` or run `pip install "paramiko>=3.4.0,<4.0.0"` (Paramiko 4+/5+ dropped `ssh-rsa` required by AX9000 Dropbear `v2017.75`).
- **Q: The router web UI (`192.168.31.1`) is in Chinese.**
  - **A:** Open it in Chrome or Edge, right-click anywhere on the page, and choose **Translate to English**.
- **Q: Xiaomi Home says *"Network connection error"*.**
  - **A:** Make sure you ran **`[3]`**, set Xiaomi Home region to **Chinese Mainland**, and temporarily disabled VPN/Private DNS on your phone.
- **Q: Can this permanently brick my AX9000?**
  - **A:** Primary bootloaders (`SBL1`, `APPSBL`, `CDT`, `MIBIB`, `TZ`) are **never touched**, `boot_wait=on` is preserved, and only the idle slot is flashed. Dual-boot rollback, raw `bdata` restore, and official TFTP recovery remain available at all times.

---

### 7. Backups, Rollback & Official TFTP Recovery

1. **Automated Backups (`Yedekler/`):** Before writing anything, `nvram_yedek_*.txt`, `bdata_yedek_*.txt`, and `SHA-256`-verified raw `bdata_ham_yedek_*.bin` are saved to your PC (router copy: `/data/bdata_backup_original.bin`).
2. **Dual-Boot Rollback to Previous Global Slot (via SSH):**
   ```sh
   nvram get flag_boot_rootfs   # If 1, switch to 0 below (if 0, switch to 1)
   nvram set flag_boot_rootfs=0
   nvram set flag_last_success=0
   nvram set flag_boot_success=1
   nvram commit && reboot
   ```
3. **Restore Original Raw `bdata` (`CN → EU`):**
   - Copy `Yedekler/bdata_backup_original_*.bin` to `/tmp/bdata_orig.bin` via `scp -O`.
   - Run via SSH: `printf '\xA5\x5A\x00\x00' > /tmp/c.bin && mtd write /tmp/c.bin crash && sync && reboot`
   - After reboot, run via SSH: `mtd write /tmp/bdata_orig.bin bdata && mtd erase crash && sync && reboot`
4. **Official Xiaomi MiWiFi Repair Tool (TFTP Recovery if Orange LED):**
   - Set your PC's Ethernet adapter to static IP **`192.168.31.100`** (subnet `255.255.255.0`) and temporarily pause Windows Firewall.
   - Launch **Xiaomi MiWiFi Repair Tool**, select an official `.bin` image, unplug router power, hold the **Reset** pinhole while plugging power back in, release once the LED blinks orange, and power-cycle once it blinks blue.

---

### 8. Security, Regulatory Notice & License
- **Zero External Telemetry / No Admin Needed:** Communicates strictly with your local router over LAN.
- **RF Compliance Notice:** `CountryCode=CN` and `30 dBm (1000 mW)` exceed ETSI/EU/Turkey legal EIRP limits. You are solely responsible for complying with local wireless regulations.
- **License:** Open-source under the [MIT License](LICENSE). Use at your own risk.

---

### 9. Support

This tool is free. If it helps you, you can support me. It is entirely optional.

<a href="https://github.com/sponsors/Leekin2"><img src="https://img.shields.io/badge/Sponsor-EA4AAA?style=for-the-badge&logo=githubsponsors&logoColor=white" alt="Sponsor on GitHub" height="28"></a> <a href="https://buymeacoffee.com/leekin"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy Me a Coffee" height="28"></a>

---
**Anahtar Kelimeler / Keywords:** `Xiaomi AX9000 Global to China ROM`, `Xiaomi AX9000 Globalden Çin ROMuna Geçiş`, `RA70 China Developer 1.0.140`, `AX9000 Sıfırdan Kurulum`, `AX9000 Xiaomi Home Fix`, `AX9000 BData EU to CN`, `AX9000 Qualcomm Secure Boot atf=1`, `AX9000 Docker Wipe Fix`, `AX9000 1000mW 30dBm`, `AX9000 SSH Unlock`, `xmir-patcher`
