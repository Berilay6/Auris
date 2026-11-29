# SCRUM-6 / SCRUM-7 — Kararlar ve yapılacaklar

Tarih: 23 Kasım 2026 · Hazırlayan: Beril (Claude ile) · Kaynak: `docs/open-decisions-scrum-7.md`

**Kural:** "Karar" alanı boş bırakılan maddelerde o maddedeki **öneri** uygulanır.

İki bölüm var:
- **Bölüm 2 — Yanki:** SCRUM-6 kapanmadan yapılacaklar. Ağ (`base.net.xml`) bunların sonunda **tek seferde** yeniden üretilir.
- **Bölüm 3 — Beril:** SCRUM-6 kapandıktan sonra SCRUM-7 içinde yapılacaklar. Yeni ağla yeniden koşum yapılır ve sayılar güncellenir.

---

## 1. Özet

| Madde | Konu | Karar | Kim | Ne zaman |
|---|---|---|---|---|
| A1 | 100 km/s hız sınırı | (a) tip dosyası, 11,18 m/s | Yanki | SCRUM-6 |
| A2 | SUMO sürümü | (a) pip `eclipse-sumo==1.28.0` | Yanki (`Dockerfile.api`), Beril (`Dockerfile.worker`) | SCRUM-13 / SCRUM-14 |
| A3 | Checksum CRLF/LF | Öneri: 4 adımın hepsi | Yanki | SCRUM-6 |
| A4 | requirements eksik | Öneri | Yanki | SCRUM-6 |
| A5 | Segment sayısı | Segment = edge, Jira'ya yazılacak | Yanki | SCRUM-6 |
| A6 | sumo-gui göz kontrolü | Kontrol listesi (2.5) | Yanki | SCRUM-6 |
| A7 | `primary_link` silinmesi | Geri alınacak | Yanki | SCRUM-6 |
| A8 | Depolama kurallarına uyum | Öneri: A3 ile aynı committe | Yanki | SCRUM-6 |
| A9 | Sınır koordinatları iki yerde | Evet, yaml'dan okunacak | Yanki | SCRUM-6 |
| B1–B8 | SCRUM-7 ayarları | Öneriler kalıcı. B1 yeni ağla yeniden kontrol edilecek. | Beril | SCRUM-7 |
| C1, C2, C5, C7 | | Öneri, ek iş yok | — | — |
| C3 | Geçici `sumo-dev` imajı | Worker imajı 1.28 olunca silinecek | Beril | SCRUM-14 sonrası |
| C4 | Örnek edgedata paylaşımı | (b) + (a) | Beril | SCRUM-7 |
| C6 | R13 ölçüm ortamı | `--cpus 4 --memory 8g` | Beril | SCRUM-7 |

### Sıra

```
0. Beril : mevcut SCRUM-7 işini push eder (.gitattributes'taki *.sh satırı dahil)
1. Yanki : 2.1 → 2.6 tek PR; ağ en sonda bir kez yeniden üretilir
2. Yanki : 2.7 Dockerfile.api (SCRUM-13); 1. ile paralel olabilir
3. Beril : Bölüm 3 (yeni ağ main'e girdikten sonra)
```

Adım 0 önce yapılmalı, çünkü Yanki de `.gitattributes`'a satır ekleyecek. Böylece çakışma olmaz.

---

## 2. Yanki — SCRUM-6 içinde

### 2.1 A9: Sınır koordinatları yalnızca `pilot_region.yaml`'da

**Karar:** Koordinatlar yalnızca `pilot_region.yaml`'da dursun. netconvert onları betikten alsın.

**Nasıl:**
- `config/sumo/netconvert.netccfg`: `keep-edges.in-geo-boundary` satırını ve "keep aligned" yorumunu sil.
- `backend/auris/network/bootstrap.py` → `build_base_network`:
  - `pilot_config_path` içinden `region.boundary.polygon` listesini oku (PyYAML zaten `bootstrap.txt`'te var).
  - Listeyi `"lon,lat,lon,lat,..."` biçiminde tek bir metne çevir.
  - `run_netconvert(..., extra_args=["--keep-edges.in-geo-boundary", boundary])` ile ver.
- **Tampon kullanma:** `buffer_m` değeri yalnızca OSM indirme içindir. netconvert bugün tamponsuz poligonu kullanıyor; topoloji değişmesin diye öyle kalsın.
- `pilot_config_path` artık zorunlu. Dosya yoksa hata ver.

### 2.2 A3 + A8: LF satır sonu, atomik yazma, `DataLayout`

**Karar:** A3'teki 4 önerinin hepsi uygulanır. A8 de aynı commit'e girer.

**Nasıl:**

1. **`.gitattributes`'a ekle:**
   ```
   # Base network files are checksummed: keep them byte-identical on every OS
   auris-data/base_network/base.net.xml -text
   auris-data/base_network/*.meta.json -text
   ```
2. **Ağı her zaman LF ile yaz** (`bootstrap.py`):
   - `normalize_net_xml_header` dosyaya yazmasın, düzeltilmiş metni döndürsün. `read_text` dosyayı okurken CRLF'i zaten `\n`'e çeviriyor.
   - `build_base_network` bu metni `atomic_write_text(out_path, text)` ile yazsın. Bu fonksiyon satır sonlarına dokunmaz. Elle yapılan `.tmp` + `os.replace` kodu da gereksiz hale gelir.
   - meta dosyası `atomic_write_json(meta_path, meta)` ile yazılsın.
3. **Config dosyalarının özetini LF'e göre al** (A3 öneri 4):
   - Yeni bir fonksiyon ekle:
     ```python
     def sha256_of_text(path: Path) -> str:
         """SHA-256 of a text file with CRLF normalized to LF (same on every OS)."""
         return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
     ```
   - Bunu `netccfg_sha256`, `pilot_region_config_sha256` ve yeni `typemap_sha256` (2.3) için kullan.
   - `.osm` ve `base.net.xml` için `sha256_of` aynen kalsın. Bu dosyalar zaten bayt bayt korunuyor.
4. **`DataLayout`** (storage notu kuralları, `.claude/skills/auris-notes/notes/backend/storage.md`):
   - `backend/auris/cli/build_base_network.py` içindeki `resolve_data_dir` fonksiyonu `AURIS_DATA_DIR`'ı doğrudan okuyor. Bunun yerine `DataLayout.from_env()` kullanılsın; `--output-dir` verilirse `DataLayout(<değer>)`.
   - Yollar `layout.base_network_dir` üzerinden kurulsun.
5. **Testler** (`backend/tests/unit/network/`):
   - Üretilen metinde `\r` olmadığını kontrol eden bir test.
   - `sha256_of_text` fonksiyonunun CRLF ve LF içerikte aynı özeti verdiğini kontrol eden bir test.
6. **Ara kontrol:** 2.1 ve 2.2 yapıldıktan sonra, 2.3'e geçmeden ağı bir kez üret.
   - `sha256`, git'teki LF dosyanın özeti olan **`e2f0866d…`** ile aynı çıkmalı. Bu, yapılan değişikliklerin ağı değiştirmediğini kanıtlar.
   - Aynı çıkmazsa `diff` al. Fark yalnızca başlık yorumundaysa sorun yok.

> SCRUM-5'teki `backend/auris/cli/bootstrap_network.py` da meta dosyasını `write_text` ile yazıyor. Bu iş SCRUM-6'nın kapsamında değil; Kaan'a iletilsin.

### 2.3 A1 + A7: Hız tip dosyası ve `primary_link`

**Karar:** A1 (a). Etiketsiz yollar 11,18 m/s (25 mph) alacak. A7'deki silme geri alınacak.

**Nasıl:**
1. Yeni dosya `config/sumo/osm-speeds.typ.xml`:
   - `$SUMO_HOME/data/typemap/osmNetconvert.typ.xml` içinden `highway.primary`, `highway.primary_link` ve `highway.secondary` satırlarını **olduğu gibi** kopyala.
   - Yalnızca `speed="11.18"` değerini değiştir.
   - `highway.residential` (varsayılan 13,89 m/s) da 11,18 yapılabilir. Sen karar ver ve Jira yorumuna yaz.
2. `build_base_network`, `extra_args` ile şunu versin:
   ```
   --type-files <SUMO_HOME>/data/typemap/osmNetconvert.typ.xml,<repo>/config/sumo/osm-speeds.typ.xml
   ```
   İki dosya birlikte verilmeli. `--type-files` verildiğinde netconvert kendi varsayılan OSM tiplerini yüklemez; ikinci dosya birincinin üzerine yazar.
   `SUMO_HOME` değeri: ortam değişkeni varsa o, yoksa `import sumo; sumo.SUMO_HOME`.
3. meta dosyasına `typemap_file` ve `typemap_sha256` alanlarını ekle.
4. `netconvert.netccfg` → `remove-edges.by-type` listesinden **`highway.primary_link`'i çıkar**.

**Kontrol:**
- `grep -c 'speed="27.78"' base.net.xml` sonucu `0` olmalı.
- OSM way `993383311` (3rd Ave, E 58th St civarı, yaklaşık 23 m) ağda yer almalı.

### 2.4 A4: requirements

**Karar:** Öneri uygulanır.

| Dosya | Değişiklik |
|---|---|
| `backend/requirements/bootstrap.txt` | `eclipse-sumo==1.28.0` ve `sumolib==1.28.0` ekle |
| `backend/requirements/base.txt` | `sumolib==1.28.0` ekle (api ve worker ikisi de kullanıyor) |
| `backend/requirements/api.txt` | `sumolib>=1.28,<2` satırını sil, `base.txt`'ten gelecek |

**Kontrol:** Temiz bir venv'de `pip install -r bootstrap.txt` çalıştırıldıktan sonra `python -m auris.cli.build_base_network --force` çalışmalı.

### 2.5 Ağı yeniden üret + A6 göz kontrolü

```
cd backend
python -m auris.cli.build_base_network --force --gui
```

**sumo-gui ve meta dosyasında kontrol listesi:**

| # | Kontrol | Beklenen | Değilse |
|---|---|---|---|
| 1 | "Minor green … left-turn lane missing" uyarıları | A1 sonrası **kaybolmuş** olmalı (hız artık 19,44 m/s'in altında) | Kalan uyarıları Jira'ya yaz |
| 2 | Oluşturulmayan 2 trafik ışığı (`12673751272`, `12834723262`) | Sınırdaki çıkmaz uçlarda. **Kabul edilir.** | İçerideyse netccfg'ye bak |
| 3 | `strongly_connected_component_sizes` | Bağlantısız kavşakların hepsi sınırda (tek yönlü yol uçları). **Kabul edilir.** `primary_link` geri gelince sayı düşebilir. | İçeride olan varsa netccfg'yi düzelt. Haritayı genişletmek çözüm değil. |
| 4 | 3rd Ave / E 58th St'deki bağlayıcı | Görünüyor, araç geçebiliyor | — |
| 5 | Yeni edge sayısı (`total_edges`) | 99'dan 100–101'e çıkabilir | Sayıyı 2.6'ya yaz |

Ardından `base.net.xml` ve `base.net.xml.meta.json` dosyalarını commit'le.

### 2.6 A5: SCRUM-6 Jira yorumu

**Karar:** Segment = edge (her yön için bir blok). Bu tanım KPI'ları, ısı haritasını ve R18'i doğrudan etkiliyor.

**Yorumda olması gerekenler:**
- Yeni edge sayısı ve neden 40–50 değil: her yön ve her blok ayrı bir edge.
- Yapılan değişiklikler: A1 (hız), A7 (`primary_link`), A3/A8 (LF, atomik yazma), A9 (sınır yaml'da).
- Yeni `sha256` değeri ve netconvert sürümü (1.28.0).
- A6 kontrol listesinin sonucu.

### 2.7 A2: `Dockerfile.api` base aşaması (SCRUM-13)

**Karar:** (a). apt ile kurulan 1.15 kaldırılıp yerine pip ile `eclipse-sumo==1.28.0` kurulacak.

**Nasıl:** `backend/Dockerfile.api` içindeki `base` aşamasında:
- `apt-get install sumo sumo-tools` satırını şununla değiştir:
  ```dockerfile
  # Shared libraries the pip SUMO binaries link against (also needed by headless sumo)
  RUN apt-get update \
      && apt-get install -y --no-install-recommends \
         libgl1 libx11-6 libxext6 libxrender1 libatomic1 libexpat1 \
      && rm -rf /var/lib/apt/lists/*
  RUN pip install "eclipse-sumo==1.28.0"
  ```
- `SUMO_HOME=/usr/share/sumo` satırını `SUMO_HOME=/usr/local/lib/python3.11/site-packages/sumo` yap.
- Kontrol: `sumo --version` çıktısı 1.28.0 olmalı ve `$SUMO_HOME/tools/randomTrips.py` dosyası bulunmalı.
- **`base` aşaması `Dockerfile.worker` ile birebir aynı olmak zorunda.** Son halini Beril'e ilet (3.5).

---

## 3. Beril — SCRUM-6'dan sonra, SCRUM-7 içinde

### 3.1 Yeni ağı al
- Bölüm 2 main'e girdikten sonra `git pull` yap.
- `.gitattributes` değiştiği için eski CRLF kopya diskte kalır. Bir kez dosyayı sil ve yeniden al:
  ```
  rm auris-data/base_network/base.net.xml
  git checkout -- auris-data/base_network/base.net.xml
  ```
- `sha256sum` sonucu meta dosyasındaki değerle aynı olmalı.

### 3.2 Yeniden koşum (C6 ile birlikte)
- `scripts/manual_sumo_run.sh` betiğini `docker run --cpus 4 --memory 8g ...` ile 3 kez çalıştır.
- Makine bilgisini (CPU modeli, Docker Desktop/WSL sürümü) not al.
- **B1'i yeniden kontrol et:** Hız 100'den 40 km/s'e indiği için araçlar ağda daha uzun kalacak. `PERIOD=1.2` ile teleport çıkarsa 1,5 sn'yi dene ve 0 teleport veren değeri seç.
- B3: `--validate` ile atılan yolculuk oranını yeniden ölç (şu an %2,4).

### 3.3 Dokümanları güncelle
- `docs/data-layout.md`: edge sayısı, edgedata satır sayısı (24 × yeni edge sayısı), süreler, atılan yolculuk oranı ve gerekiyorsa yeni PERIOD.
- `docs/open-decisions-scrum-7.md`: "Karar" alanlarını bu dosyaya göre doldur, durum işaretlerini ✅ yap.

### 3.4 C4: Örnek edgedata
- **(b)** İlk 2 aralığı (2 × `<interval>`) `backend/tests/fixtures/edgedata-output.sample.xml` dosyasına koy. S2 parser testleri bunu kullanacak.
- **(a)** Tam `edgedata-output.xml` dosyasını SCRUM-7 Jira kaydına ek olarak yükle.

### 3.5 A2 + C3: Worker imajı (SCRUM-14)
- `backend/Dockerfile.worker` dosyasının `base` aşamasını Yanki'nin `Dockerfile.api`'deki base aşamasıyla birebir aynı yap (2.7).
- Kontrol: worker imajında `sumo --version` 1.28.0 vermeli ve `manual_sumo_run.sh` çalışmalı.
- **C3:** Kontrol geçince `deploy/sumo-dev/` klasörünü sil. `docs/data-layout.md`'deki `auris-sumo-dev:1.28.0` komutlarını worker imajıyla değiştir.

### 3.6 SCRUM-7 Jira yorumu
- `open-decisions-scrum-7.md` Bölüm 5'teki taslağı yeni sayılarla güncelle.
- "Açık konular" satırını, kapanan maddeleri (A1, A2, A3) yazacak şekilde değiştir.
- Gönder.

### 3.7 Değişiklik gerektirmeyenler
- **B2, B4–B8:** Öneriler kalıcı.
- **C1:** `edgedata.add.xml` iş klasörüne kopyalanmaya devam eder.
- **C2:** `manual_sumo_run.sh`, `simulation/runner.py` yazılınca silinir.
- **C5:** Isınma süresi R2 (gerçek talep) geldiğinde eklenir.
- **C7:** `*.sh text eol=lf` kalır.

---

## 4. Ekip notlarına taşınacaklar (`/note`)

Bölüm 2 ve 3 bitince şu kalıcı kararlar ekip notlarına eklensin. Sonra `open-decisions-scrum-7.md` ve bu dosya silinebilir.

- Ekip SUMO sürümü **1.28.0**, her yerde pip ile kurulur (A2, A4).
- **Segment = edge** (her yön için bir blok) (A5).
- `base_network` dosyaları git'te `-text`, LF olarak yazılır. Config dosyalarının özeti LF'e normalleştirilerek alınır (A3).
- Pilot bölge sınırının tek kaynağı `config/pilot_region.yaml` (A9).
- Etiketsiz OSM yollarının hızı `config/sumo/osm-speeds.typ.xml` dosyasından gelir (A1).
