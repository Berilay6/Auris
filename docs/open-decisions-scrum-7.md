# SCRUM-7 — Yapılanlar ve açık kararlar

Son güncelleme: 29 Kasım 2026 · Hazırlayan: Beril (Claude ile)

Bu bir çalışma belgesidir. SCRUM-7 şu an aşağıdaki **önerilerle** yapıldı.
Kararlar verildikçe "Karar" alanı doldurulacak ve ilgili dosyalar
güncellenecek. Kalıcı kararlar sonunda `/note add` ile ekip notlarına
(`.claude/skills/auris-notes/notes/`) taşınacak. Bu dosya o zaman silinebilir.

Durum işaretleri: 🟡 açık (öneriyle ilerlendi) · ✅ karar verildi · ⛔ bekliyor (iş yapılmadı)

---

## 1. Yapılanlar

### 1.1 SCRUM-6 incelemesi (Yanki'nin işi)
- `netconvert.netccfg`, `bootstrap.py`, `sumo/cli.py`, `build_base_network.py` ve meta dosyası incelendi.
- Ağ, SUMO 1.28.0 ile Docker'da yeniden üretildi. **Topoloji birebir aynı** (99 edge, 56 kavşak, 41 ışıklı). Satır sonları eşitlenince dosya **bayt bayt aynı**.
- Bulgular aşağıda, Bölüm 2'de.

### 1.2 SUMO kurulumu
- Yerel kurulum (`pip install eclipse-sumo==1.28.0`, venv `C:\Users\aydin\.venvs\auris`) denendi. **Windows Akıllı Uygulama Denetimi** imzasız SUMO `.exe`'lerini engelledi (WinError 4551). Kapatılırsa Windows sıfırlanmadan geri açılamadığı için kapatılmadı.
- Çözüm: Docker'da geçici geliştirme imajı **`auris-sumo-dev:1.28.0`** → `deploy/sumo-dev/Dockerfile`.
  - Taban: worker ile aynı (`python:3.11-slim-bookworm`).
  - SUMO: pip `eclipse-sumo==1.28.0` + `sumolib==1.28.0`. Worker imajı ise apt üzerinden 1.15.0 kuruyor.
  - pip SUMO'nun istediği 6 sistem kütüphanesi eklendi: `libgl1 libx11-6 libxext6 libxrender1 libatomic1 libexpat1`.

### 1.3 SCRUM-7 dosyaları

| Dosya | Durum | İçerik |
|---|---|---|
| `config/sumo/edgedata.add.xml` | yeni | Her edge için 300 sn'lik ölçüm. begin/end yok (simülasyon penceresini izliyor). |
| `config/sumo/sumo.sumocfg.template` | yeni | Python `string.Template` ile işe özel `sumo.sumocfg` üretiliyor (`${net_file}`, `${route_file}`, `${begin}`, `${end}`, `${seed}`). |
| `scripts/manual_sumo_run.sh` | yeni | Zincirin tamamı: randomTrips + duarouter → sumo → edgedata, adım adım süre ölçümüyle. |
| `deploy/sumo-dev/Dockerfile` | yeni | Geçici SUMO 1.28 imajı. |
| `docs/data-layout.md` | dolduruldu | Veri dizini düzeni, komutlar, çıktı formatı, ölçümler. |
| `.gitattributes` | +1 satır | `*.sh text eol=lf`. Windows'ta checkout edilen betik Linux konteynerinde bozulmasın diye. |

### 1.4 Sonuçlar

> **29 Kasım güncellemesi:** SCRUM-6 düzeltmelerinden (A1, A7) sonra ağ 101 edge oldu ve ölçüm
> `auris/worker:latest` (SUMO 1.28.0) imajıyla, `--cpus 4 --memory 8g` sınırıyla tekrarlandı.
> Güncel sayılar `docs/data-layout.md` §3.7'de. Özet: 1,2 sn → 0 teleport, toplam **7,4–10,1 sn**;
> 0,8 sn'de artık kilitlenme yok (0 teleport, 12,4 sn); kilitlenme 0,5 sn'de başlıyor (2372 teleport, 105,7 sn).
> Örnek koşum: `auris-data/jobs/457b903d-4c57-466c-b6f3-4a5fdfa5ca74/`.
> Aşağıdaki tablo ilk ağın (21 Kasım) sonuçlarıdır.

**Örnek koşum (ilk ağ):** `auris-data/jobs/6e08e56a-c3f5-443e-96d5-58aeb019c763/`
- 6000 araç, 0 teleport.
- 24 aralık × 99 edge = 2376 edgedata satırı.
- Aynı ayarlarla iki koşum birebir aynı edgedata ve rota çıktısını verdi.

| PERIOD | Araç/saat | Araç | Teleport | Ort. zaman kaybı | Toplam süre |
|---|---|---|---|---|---|
| 2,0 sn | 1800 | 3600 | 2 | 89 sn | 10,1 sn |
| **1,2 sn (seçilen)** | **3000** | **6000** | **0** | **94 sn** | **13,5–15,3 sn** (3 koşum) |
| 0,8 sn | 4500 | 9001 | 1747 (kilitlenme) | 695 sn | 128,8 sn |

**R13 için ilk fikir:**
- Normal yoğunlukta koşum yaklaşık 15 sn sürüyor; 180 sn sınırının çok altında.
- **Risk:** Ağ kilitlenince süre 10 kattan fazla artıyor. Kullanıcının uyguladığı bir müdahale (örneğin şerit kapatma) ağı kilitlerse 180 sn'ye yaklaşabilir.

**Ölçüm ortamı:**
- Docker Desktop (WSL 2): 8 CPU, yaklaşık 4 GB bellek. HLD'nin referans ortamı 4 çekirdek / 8 GB.
- `sumo` tek çekirdek kullanıyor; bu yüzden fark büyük olmamalı.

### 1.5 SCRUM-7 "Bitti sayılır" durumu
- [x] Komut dizisi `docs/data-layout.md` içinde; başkası tekrar edebiliyor. Dokümandaki PowerShell komutu birebir denendi.
- [~] Örnek `edgedata-output.xml` ekiple paylaşılacak (C4). Fixture eklendi; tam dosyanın Jira'ya yüklenmesi bekliyor.
- [ ] Koşum süresi Jira yorumuna yazılacak. Taslak Bölüm 5'te.

---

## 2. Yanki'ye sorulacaklar (SCRUM-6 / SCRUM-13)

### A1. ✅ 79 şeritte hız sınırı 100 km/s (27,78 m/s)
- **Bulgu:** OSM'de `maxspeed` etiketi olmayan `primary`/`secondary` yollar netconvert'in varsayılan hızını almış. Etiketi olan yollar doğru şekilde 25 mph (11,18 m/s).
- **Etkilenen yollar:** E 57th St'nin çoğu, Lexington Ave'nin çoğu, 3rd Ave'nin bir kısmı ve E 49th / 50th / 53rd / 54th St'nin bazı blokları. Toplam 29 edge.
- **Kanıt:** SCRUM-7 çıktısında `speed=15.92` iken `speedRelative=0.57`. Yani SUMO bu yolun hız sınırını 27,78 m/s olarak görüyor.
- **Etkisi:** Seyahat süreleri ve gecikmeler gerçekçi değil. R10 (+60 sn darboğaz eşiği) ve R11 (GEH kalibrasyonu) sapar.
- **Soru:** Bilinçli bir tercih miydi? Nasıl düzeltelim?
  - (a) netconvert'e tip dosyası (typemap) vererek `primary`/`secondary` varsayılan hızını 11,18 m/s yapmak,
  - (b) `--default.speed` gibi genel bir ayar,
  - (c) OSM tarafında düzeltmek.
- **Öneri:** (a). SCRUM-6 kapanmadan yapılsın. `base.net.xml` ve checksum değişir; SCRUM-7 komutlarını yeniden koşmak 15 sn sürer.
- **Şu an:** Ağ olduğu gibi kullanıldı.
- **Karar:** a — `config/sumo/osm-speeds.typ.xml`; primary/secondary/primary_link/residential/unclassified 11,18 m/s (Yanki, 2ae4b1f)

### A2. ✅ SUMO sürümü: geliştirmede 1.28, Docker'da 1.15
- **Bulgu:** `base.net.xml` netconvert 1.28.0 ile üretilmiş. `Dockerfile.worker` ve `Dockerfile.api` Debian bookworm'un apt paketini kuruyor: 1.15.0, yaklaşık 3 yıl eski.
- **Soru:** Ağı hangi kurulumla ürettin? 1.28.0'ı ekip sürümü olarak sabitleyelim mi?
- **Seçenekler:**
  - (a) İmajlarda pip `eclipse-sumo==1.28.0` + 6 sistem kütüphanesi (`deploy/sumo-dev/Dockerfile` ile aynı yöntem),
  - (b) Resmi SUMO PPA veya `ghcr.io/eclipse-sumo/sumo` imajı,
  - (c) Ağı 1.15 ile yeniden üretmek.
- **Öneri:** (a). Her yerde aynı sürüm olur ve yöntem denendi. İmaj yaklaşık 150 MB büyür.
- **Not:** `base` aşaması `Dockerfile.api` (SCRUM-13, Yanki) ile aynı olmak zorunda. Değişiklik ikisinde birden yapılmalı. `Dockerfile.worker` SCRUM-14 (Beril).
- **Şu an:** SCRUM-7 geçici `auris-sumo-dev` imajıyla yapıldı.
- **Karar:** a — `Dockerfile.api` (Yanki, 2ae4b1f) ve `Dockerfile.worker` (Beril, SCRUM-14) pip `eclipse-sumo==1.28.0`; base aşamaları aynı

### A3. ✅ Checksum işletim sistemine göre değişiyor
- **Bulgu:**
  - Meta dosyasındaki `sha256: c77d9027…` değeri dosyanın **Windows satır sonlu (CRLF)** halinin özeti.
  - Git dosyayı LF olarak saklıyor. Linux'ta, Mac'te veya `core.autocrlf=false` olan bir makinede özet `e2f0866d…` çıkar.
  - Sonuç: "temel ağ değişmedi mi?" kontrolü (TH3, R5) **yanlışlıkla bozuk der**.
- **Kaynak:**
  - `bootstrap.normalize_net_xml_header` fonksiyonu Windows'ta `write_text` ile yazdığı için dosyayı CRLF'e çeviriyor.
  - Kaan SCRUM-5'te `.osm` için `.gitattributes`'a `-text` eklemişti; `base.net.xml` için eklenmemiş.
  - Aynı sorun meta dosyasındaki `netccfg_sha256` ve `pilot_region_config_sha256` değerleri için de geçerli.
- **Öneri:**
  1. `.gitattributes`'a `auris-data/base_network/base.net.xml -text` (ve meta.json) eklemek.
  2. `normalize_net_xml_header` içinde `write_text(..., newline="\n")` kullanmak.
  3. Ağı LF ile yeniden üretip meta'yı güncellemek.
  4. Config dosyalarının checksum'ı için ya LF'e normalleştirip özet almak, ya da `config/**` için `eol=lf` kuralı koymak.
- **Karar:** öneri, 4 adımın hepsi (Yanki, 2ae4b1f). Linux'ta yeniden üretilen ağ bayt bayt aynı: `3b49d112…`

### A4. ✅ `eclipse-sumo` ve `sumolib` hiçbir requirements dosyasında yok
- **Bulgu:**
  - SCRUM-6 betiği `eclipse-sumo` istiyor.
  - SCRUM-19'dan sonra `auris/network/__init__.py` `sumolib` paketini içe aktarıyor. Bu yüzden `sumolib` yoksa SCRUM-6 betiği de çalışmıyor (denendi: `ModuleNotFoundError`).
  - Yeni gelen biri ağı yeniden üretemiyor. SCRUM-16'yı (kurulumu diğer bilgisayarlarda test) etkiler.
- **Soru:** `requirements/bootstrap.txt`'e mi eklensin, yoksa ayrı bir `dev.txt` mi açılsın? `sumolib` worker/api imajlarına da girecek mi? GeoJSON üretimi backend'de çalışacaksa evet.
- **Öneri:** Geliştirme için `bootstrap.txt`'e `eclipse-sumo==1.28.0` ve `sumolib==1.28.0`; imajlar için A2 kararıyla birlikte `base.txt`'e `sumolib==1.28.0`.
- **Karar:** öneri (Yanki, 2ae4b1f)

### A5. ✅ Segment sayısı ve Jira yorumu
- **Bulgu:** "Bitti sayılır" ölçütü 40–50 segment diyor. Gerçekte 99 edge var, çünkü her yön ve her blok ayrı sayılıyor. SCRUM-6'da hiç Jira yorumu yok.
- **Soru:** Sayımı açıklayan yorumu yazar mısın? Ekip olarak "segment = edge (yön başına blok)" tanımını sabitleyelim mi? Bu tanım KPI'ları, ısı haritasını ve R18'i etkiler.
- **Öneri:** Segment = edge (99). Sayı Jira'ya yazılsın.
- **Karar:** segment = edge (her yön için bir blok); yeni ağda 101 edge

### A6. ✅ `sumo-gui` göz kontrolünün sonucu
- **Bulgu (meta dosyası):**
  - 2 trafik ışığı "hiçbir bağlantıyı kontrol etmiyor" uyarısıyla oluşturulmamış.
  - 12 tane "minor green … left-turn lane missing" uyarısı var.
  - Kenarda 4 kavşak tam bağlı değil (52/56).
- **SCRUM-7'de görülen etki:** randomTrips'in rastgele seçtiği çiftlerin %2,4'ünde (145 yolculuk) rota yok. `--validate` bunları atıp yenilerini üretiyor.
- **Soru:** Göz kontrolünde bir sorun gördün mü? Bu uyarılar kabul edildi mi?
- **Karar:** kabul edildi. Yeni ağda (53/57) 4 tekil kavşağın hepsi E 49th St güney sınırında: 3 çıkmaz uç (2'si oluşturulmayan ışıklar) ve 3rd Ave / E 49th St köşesi (yalnızca bölge dışından girilen bir giriş noktası). Minor green uyarıları A1 ile kayboldu.

### A7. ✅ `primary_link` yolları neden silindi?
- **Bulgu:** netccfg `highway.primary_link` yollarını (bağlantı ve sağa dönüş cepleri) atıyor.
- **Soru:** Bilinçli bir tercih miydi? R3'teki SLIP_LANE_ADDITION müdahalesiyle doğrudan ilgili.
- **Karar:** geri alındı (Yanki, 2ae4b1f)

### A8. ✅ SCRUM-6 kodunun SCRUM-11 depolama kurallarına uyumu
- **Bulgu:** Meta dosyası `write_text` ile yazılıyor (atomik değil), yollar `DataLayout` olmadan kuruluyor. SCRUM-11 sonradan geldiği için anlaşılır bir durum.
- **Soru:** SCRUM-6 içinde mi düzeltelim, ayrı küçük bir görevde mi?
- **Öneri:** A3 düzeltmesiyle aynı committe.
- **Karar:** öneri, A3 ile aynı committe (Yanki, 2ae4b1f)

### A9. ✅ Sınır koordinatları iki yerde tekrar ediyor
- **Bulgu:** Köşe koordinatları hem `pilot_region.yaml`'da hem `netconvert.netccfg`'de yazılı.
- **Soru:** Betik koordinatları yaml'dan okuyup netconvert'e argüman olarak versin mi?
- **Öneri:** Evet, ama düşük öncelikli.
- **Karar:** evet, sınır `pilot_region.yaml`'dan okunuyor (Yanki, 2ae4b1f)

---

## 3. SCRUM-7 kararları (önerilerle uygulandı)

| # | Konu | Şu an uygulanan (öneri) | Neden | Karar |
|---|---|---|---|---|
| B1 | Talep yoğunluğu | `PERIOD=1.2` sn → 3000 araç/saat, 6000 araç | Yoğun ama kilitlenmiyor (0 teleport). 0,8 sn'de ağ kilitlendi. | ✅ öneri |
| B2 | Zaman ekseni | 07:00–09:00 = 25200–32400 sn (gece yarısından itibaren) | R7'deki "Peak 07–09" ile birebir eşleşiyor | ✅ öneri |
| B3 | Rota doğrulama | `--validate`, `--fringe-factor 10`, `--min-distance 300` | Tam bağlı olmayan 4 kavşak; Midtown'da trafiğin çoğu bölgeden geçen trafik | ✅ öneri |
| B4 | edgedata periyodu | 300 sn (24 aralık) | S1 zaman serisi için yeterli çözünürlük, dosya küçük (~850 KB) | ✅ öneri |
| B5 | Rastgelelik | `seed=42` (netconvert ile aynı) | Tekrar üretilebilirlik (denendi) | ✅ öneri |
| B6 | Çıktıların yeri | `auris-data/jobs/<uuid>/` | Storage kurallarıyla ve gerçek worker yerleşimiyle uyumlu | ✅ öneri |
| B7 | Süre ölçümü | Adım adım: randomTrips + duarouter / sumo / toplam (`timing.txt`) | R13 uçtan uca süre için, ama darboğazı görmek için adımlar ayrı | ✅ öneri |
| B8 | Teleport süresi | `time-to-teleport=300` (SUMO varsayılanı) | Kilitlenmeler sonsuz sürmesin; teleport sayısı bir kalite göstergesi | ✅ öneri |

## 4. Uygulama sırasında çıkan yeni kararlar

### C1. ✅ `edgedata.add.xml` iş klasörüne kopyalanıyor
- **Bulgu (denendi):**
  - SUMO, ek dosyadaki göreli çıktı yolunu **o ek dosyanın klasörüne göre** çözüyor.
  - `/config` Docker'da salt okunur olduğu için çıktı yazılamıyor (`Permission denied`).
  - `--output-prefix` de bu davranışı değiştirmiyor.
- **Uygulanan:** Betik `edgedata.add.xml` dosyasını her koşumda `jobs/<id>/` klasörüne kopyalıyor. `sumo.sumocfg` de oraya üretiliyor. Böylece iş klasörü kendi başına yeterli.
- **Alternatif:** `edgedata.add.xml` dosyasını da şablon yapıp mutlak çıktı yolu vermek.
- **Öneri:** Kopyalama. Gelecekteki `simulation/workspace.py` aynı yöntemi kullanabilir.
- **Karar:** öneri: kopyalama

### C2. ✅ `scripts/manual_sumo_run.sh` depoda kalsın mı?
- **Uygulanan:** Komut dizisi tek bir betikte. Jira'daki "başkası tekrar edebiliyor" ölçütü için.
- **Soru:** Gerçek worker runner'ı (`simulation/runner.py`) yazılınca silinsin mi?
- **Öneri:** Runner gelene kadar kalsın, sonra silinsin.
- **Karar:** öneri: runner gelene kadar kalsın

### C3. ✅ `deploy/sumo-dev/Dockerfile` (geçici imaj)
- **Uygulanan:** Worker imajı 1.28'e geçene kadar SUMO işleri bu imajla yapılıyor.
- **Öneri:** A2'de (a) seçilirse bu dosya silinsin ve komutlar worker imajını kullansın.
- **Karar:** silindi; komutlar `auris/worker:latest` kullanıyor

### C4. ✅ Örnek `edgedata-output.xml` nasıl paylaşılacak?
- **Bulgu:** `auris-data/**` git dışında. Dosya yaklaşık 850 KB.
- **Seçenekler:**
  - (a) Jira'ya ek olarak yüklemek,
  - (b) Küçültülmüş bir örneği (ör. ilk 2 aralık) `backend/tests/fixtures/` altına koymak. S2'deki parser testleri için kalıcı olur.
  - (c) `.gitignore` istisnası.
- **Öneri:** (b) + (a). Testler için küçük bir fixture, ekip için tam dosya Jira'da.
- **Karar:** (b) `backend/tests/fixtures/edgedata-output.sample.xml` + (a) Jira eki

### C5. ✅ Isınma süresi (warm-up) yok
- **Bulgu:** Ağ 07:00'de boş başlıyor, bu yüzden ilk 300 sn'lik aralık olduğundan hafif görünüyor.
- **Seçenekler:** Simülasyonu 06:45'te başlatıp ölçümü 07:00'de başlatmak. Bu durumda `edgedata.add.xml`'e `begin` eklemek ya da onu da şablon yapmak gerekir.
- **Öneri:** Gerçek talep modeli (R2) geldiğinde 15 dk ısınma eklensin. Prototipte gerek yok.
- **Karar:** öneri: R2 ile birlikte

### C6. ✅ Ölçüm ortamı R13 referansıyla aynı değil
- **Bulgu:** Ölçüm Docker Desktop'ta yapıldı (8 CPU, ~4 GB). HLD'nin referans ortamı 4 çekirdek / 8 GB.
- **Öneri:** R13 resmi ölçümünde konteynere `--cpus 4 --memory 8g` sınırı verilsin, makine bilgisi de rapora yazılsın.
- **Karar:** öneri: `--cpus 4 --memory 8g`, 29 Kasım ölçümü bu sınırla yapıldı

### C7. ✅ `.gitattributes`: `*.sh text eol=lf`
- **Uygulanan:** Bu repoda `core.autocrlf=true` yaygın. Windows'ta CRLF ile checkout edilen `.sh` dosyası Linux konteynerinde çalışmaz.
- **Öneri:** Kalsın. A3 kararıyla birlikte diğer kurallar da aynı dosyaya eklensin.
- **Karar:** kalsın

---

## 5. Jira yorum taslağı (SCRUM-7) — gönderilmedi

> **Elle SUMO koşumu tamamlandı** (SUMO 1.28.0, `auris/worker:latest` imajı, seed 42, SCRUM-6 sonrası ağ: 101 edge, sha256 `3b49d112…`)
>
> - Talep: randomTrips, 07:00–09:00, 1,2 sn aralık → 6000 araç (3000 araç/saat), 0 teleport, ortalama zaman kaybı 85 sn
> - Çıktı: `edgedata-output.xml`, 300 sn × 24 aralık × 101 edge = 2424 satır. Tam dosya ekte; parser testleri için 2 aralıklık örnek `backend/tests/fixtures/edgedata-output.sample.xml`
> - **Koşum süresi (R13):** `--cpus 4 --memory 8g` sınırıyla, randomTrips + duarouter 2,2–3,5 sn, sumo 5,1–6,6 sn, **toplam 7,4–10,1 sn** (3 koşum, sonuçlar birebir aynı)
> - Yoğunluk testi: 0,8 sn (4500 araç/saat) artık kilitlenmiyor (12,4 sn). 0,5 sn'de (7200 araç/saat) ağ kilitleniyor: 2372 teleport, 105,7 sn. Kilitlenen senaryolar 180 sn sınırı için risk.
> - Worker imajı SUMO 1.28.0'a geçti (SCRUM-14, A2); geçici `auris-sumo-dev` imajı kaldırıldı.
> - Komutlar ve çıktı formatı: `docs/data-layout.md` · Kararlar: `docs/open-decisions-scrum-7.md`
