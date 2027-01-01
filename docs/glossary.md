# AURIS ortak sözlüğü

Projede geçen terimlerin kısa açıklamaları. Her sprintte büyür; kayıt silinmez.
Bir terimin anlamı değişirse kaydı güncellenir ve sprint yazılır.

- Kayıtlar alfabetik sıradadır.
- **Kullanıldığı yer:** dosya, klasör veya bileşen. Backend yolları `backend/auris/` klasörüne göredir.
- **İlk sprint:** terimin projede ilk kullanıldığı sprint. Tasarım raporlarından gelenlerde "Tasarım" yazar.
- HLD, Analiz ve Spesifikasyon raporları `docs/reports/` içinde değil. AS, MK, R, S ve TH kodları kod yorumlarından, ekip notlarından ve rapor özetlerinden derlendi; rapor metniyle karşılaştırılmadı (doğrulanamadı).

### Aktif senaryo
Kullanıcının o anda açık tuttuğu senaryo. Sunucunun belleğinde durur, yeniden başlatınca sıfırlanır.
Kullanıldığı yer: `storage/scenario_store.py`. İlk sprint: 2.

### Alan modeli
Senaryo, müdahale, iş ve sonuç gibi kavramların koddaki ortak tanımı (domain model).
Kullanıldığı yer: `domain/`. İlk sprint: 2.

### API sözleşmesi
Arayüz ile sunucunun hangi adreste ne alıp vereceğini yazan anlaşma.
Kullanıldığı yer: `docs/api/openapi.md`. İlk sprint: 2.

### AS1–AS6
Sistemin altı alt sistemi. AS1 arayüz, AS2 istekleri yöneten sunucu, AS3 yol ağı, AS4 trafik talebi, AS5 simülasyon işçisi, AS6 sonuç analizi. AS3, AS4 ve AS6 sunucunun içinde çalışır.
Kullanıldığı yer: `docker-compose.yml`, Jira etiketleri. İlk sprint: Tasarım.

### Atomik yazma
Dosyanın ya tamamen yenilenmesi ya da eski hâliyle kalması. Kesinti olsa bile yarım dosya oluşmaz.
Kullanıldığı yer: `storage/atomic.py`. İlk sprint: 1.

### ATVC
New York Ulaştırma Dairesi'nin otomatik trafik sayım veri seti (NYC Open Data, `7ym2-wayt`). Araçlar 15 dakikalık aralıklarla sayılır.
Kullanıldığı yer: `demand/cleaning.py`. İlk sprint: 1.

### Baseline
Hiç müdahale yapılmamış, bugünkü ağın simülasyon sonucu. Diğer sonuçlar aynı saat aralığının baseline'ı ile karşılaştırılır.
Kullanıldığı yer: `GET /api/results/baseline`, `domain/scenario.py`. İlk sprint: Tasarım; saat aralığı başına ayrı olması Sprint 2 kararı.

### Bootstrap
Bir kez yapılan ilk kurulum. İki yerde geçer: `scripts/bootstrap.*` Docker servislerini, `cli/bootstrap_network.py` temel yol ağını kurar.
İlk sprint: 1.

### Broker
Simülasyon işlerinin sıraya girdiği mesaj kuyruğu servisi (Valkey).
Kullanıldığı yer: `auris-broker`. İlk sprint: 1.

### Celery
Python'da uzun süren işleri kuyruktan alıp arka planda çalıştıran kütüphane.
Kullanıldığı yer: `simulation/celery_app.py`. İlk sprint: 1.

### Çalışma kopyası
Temel ağın tek bir senaryoya ait kopyası: `scenarios/<id>/modified.net.xml`. Müdahaleler temel ağa değil buna uygulanır.
Kullanıldığı yer: `network/copy_manager.py`. İlk sprint: 2.

### Denetim kopyası
İş oluşturulduğu andaki müdahalelerin, saat aralığının ve ağ parmak izinin işin içinde saklanan kopyası. Sonucun hangi girdiyle üretildiğini gösterir.
Kullanıldığı yer: `domain/job.py`, `job.json`. İlk sprint: 2.

### Depo (store)
Bir tür kaydı dosyaya yazıp okuyan sınıf; örneğin `ScenarioStore`. Git deposuyla karıştırılmamalı.
Kullanıldığı yer: `storage/`. İlk sprint: 2.

### Devir notu
Biten görevin Jira yorumuna yazılan özeti: ne yapıldı, kararlar, testler, eksikler.
Kullanıldığı yer: Jira, `/auris-task`. İlk sprint: 1.

### Devre kesici
Art arda hatalardan sonra yeni simülasyonları durduran koruma (circuit breaker). Henüz yazılmadı; `breakerOpen` hep `false` döner.
Kullanıldığı yer: `orchestration/system_status.py`. İlk sprint: 2.

### Doğrulama kapısı
Simülasyon kuyruğa girmeden önce ağın bozulup bozulmadığını denetleyen adım. Sorun varsa iş oluşturulmaz, 400 döner. Henüz yazılmadı.
Kullanıldığı yer: `network/validator.py` (boş), `POST /api/simulate`. İlk sprint: Tasarım (MK3).

### duarouter
Yolculuklardan, araçların izleyeceği yolları hesaplayan SUMO programı.
Kullanıldığı yer: `sumo/tools.py`. İlk sprint: 1.

### Edge
SUMO'da yolun tek yönlü bir parçası; genelde bir bloğun tek yönü. İki yönlü yol iki edge'dir. Pilot bölgede 101 edge var.
Kullanıldığı yer: `GET /api/network`, harita katmanı. İlk sprint: 1.

### edgedata
SUMO'nun her edge için belirli aralıklarla yazdığı ölçüm dosyası (`edgedata-output.xml`): yoğunluk, hız, bekleme süresi gibi.
Kullanıldığı yer: `analysis/parsers/edgedata_parser.py`. İlk sprint: 1.

### estimated
Saatlik hacmin en az bir 15 dakikalık dilimi ölçülmemişse konan işaret; eksik dilim aynı saatin diğer dilimlerinin ortalamasıyla doldurulmuştur.
Kullanıldığı yer: `auris-data/demand/volume_profile.json`. İlk sprint: 2.

### GEH
Modelin ürettiği araç sayısı ile gerçek sayımı karşılaştıran trafik mühendisliği ölçüsü. Küçük değer iyi uyum demektir.
Kullanıldığı yer: `analysis/validation/geh.py` (boş). İlk sprint: Tasarım (R11).

### GeoJSON
Yol ve nokta gibi harita şekillerini JSON olarak yazma biçimi.
Kullanıldığı yer: `network/geojson_exporter.py`, `GET /api/network`. İlk sprint: 1.

### Hacim profili
Bir yoldan günün her saatinde ortalama kaç araç geçtiğini gösteren 24 değer.
Kullanıldığı yer: `demand/volume_profile.py`. İlk sprint: 2.

### Hata kataloğu
Sunucunun döndürebileceği hata kodlarının, HTTP durumlarının ve metinlerinin tek listesi.
Kullanıldığı yer: `api/schemas/errors.py`, `docs/api/openapi.md`. İlk sprint: 2.

### healthy
Docker'ın sağlık denetiminden geçen servis.
Kullanıldığı yer: `docker-compose.yml`. İlk sprint: 1.

### HLD
High Level Design: sistemin üst düzey tasarım raporu. Kod ve Jira'daki "HLD §" ifadeleri bu raporun bölümleridir.
İlk sprint: Tasarım.

### iç edge
Kavşağın içindeki, kimliği `:` ile başlayan kısa bağlantı. Yol parçası sayılmaz, haritada gösterilmez.
Kullanıldığı yer: `analysis/parsers/edgedata_parser.py`. İlk sprint: 2.

### İş (job)
Tek bir simülasyon isteğinin kaydı. Durumu PENDING, RUNNING, COMPLETED veya FAILED olur.
Kullanıldığı yer: `domain/job.py`, `GET /api/jobs/{jobId}`. İlk sprint: Tasarım.

### Kilitli edge
Araçların neredeyse hiç ilerlemediği yol. SUMO bu yol için seyahat süresi yazmaz; ortalamadan sessizce düşürülmemelidir.
Kullanıldığı yer: `analysis/parsers/edgedata_parser.py`. İlk sprint: 2.

### Manifest
Temel ağın kimlik kartı: kaynak, tarih, program sürümleri ve SHA-256 parmak izi.
Kullanıldığı yer: `auris-data/base_network/manifest.json`. İlk sprint: 2.

### MK1–MK6
HLD'deki altı mimari karar. İlk sprint: Tasarım. Kullanıldığı yer: `docs/adr/` (dosyalar henüz boş), kod yorumları.

| Kod | Karar |
|---|---|
| MK1 | SUMO ayrı bir program olarak dışarıdan çalıştırılır |
| MK2 | Temel ağ değişmez, her senaryo kendi kopyasında çalışır |
| MK3 | Simülasyondan önce eş zamanlı doğrulama kapısı |
| MK4 | Simülasyonlar iş kuyruğuyla arka planda çalışır |
| MK5 | Veritabanı yok, kalıcılık dosyalarla sağlanır |
| MK6 | Sonuçlar sunucuda özetlenir, ham çıktı tarayıcıya gönderilmez |

### Müdahale
Kullanıcının ağda denediği değişiklik. Altı tipi var: şerit kapatma/ekleme, tek yön yapma, yol tipi/hız değiştirme, kavşak dönüştürme, ayrı dönüş şeridi (slip lane) ekleme, bağlantı yolu (bypass) ekleme.
Kullanıldığı yer: `domain/intervention.py`, `config/interventions.yaml`. İlk sprint: Tasarım (R3).

### netconvert
OpenStreetMap verisini SUMO ağına çeviren program.
Kullanıldığı yer: `network/bootstrap.py`. İlk sprint: 1.

### Node
SUMO ağındaki kavşak veya yol ucu (junction). Pilot bölgede 57 node var.
Kullanıldığı yer: `GET /api/network`. İlk sprint: 1.

### OD matrisi
Hangi bölgeden hangi bölgeye kaç yolculuk yapıldığını gösteren tablo (origin–destination). Henüz üretilmiyor.
Kullanıldığı yer: `demand/` (planlanan `od_matrix.json`). İlk sprint: Tasarım (R2).

### od2trips
OD matrisinden tek tek yolculuk üreten SUMO programı.
Kullanıldığı yer: `sumo/tools.py`. İlk sprint: 2.

### ODbL
OpenStreetMap verisinin lisansı. Kaynağın haritada gösterilmesini ister.
Kullanıldığı yer: `THIRD_PARTY_NOTICES.md`, harita atfı. İlk sprint: 2.

### Pane
Harita kütüphanesi Leaflet'te üst üste binme sırası belli olan katman. Arka plan 400, yollar 450, kavşaklar 460.
Kullanıldığı yer: `frontend/src/components/map/NetworkMap.jsx`. İlk sprint: 2.

### R1–R18
Projenin gereksinimleri. İlk sprint: Tasarım. Kullanıldığı yer: Jira etiketleri, kod yorumları.

| Kod | Gereksinim |
|---|---|
| R1 | Yol ağını yükleyip göstermek |
| R2 | Trafik talebi üretmek |
| R3 | Müdahale tipleri |
| R4 | Değişen ağı doğrulamak |
| R5 | Temel ağın bütünlüğünü korumak |
| R6 | Simülasyonu arka planda çalıştırmak (202 ve iş kimliği) |
| R7 | Saat aralığı seçmek; varsayılan 07:00–09:00 |
| R8 | Simülasyon çıktısından metrik üretmek |
| R9 | Isı haritası, zaman serisi ve karşılaştırma tablosu |
| R10 | Darboğaz uyarısı |
| R11 | GEH ile doğrulama |
| R12 | KL ile doğrulama |
| R13 | Koşu en çok 180 saniye |
| R14 | Harita çizimi en çok 3 saniye |
| R15 | Hata bildirimi en çok 2 saniye |
| R16 | Docker ile taşınabilirlik |
| R17 | Girdi doğrulama ve güvenli program çalıştırma |
| R18 | Müdahale başarı oranı |

### S1–S5
Arayüz ekranları: S1 harita ve panel, S2 müdahale paneli ve sepeti, S3 simülasyon ilerleme penceresi, S3b doğrulama hatası penceresi, S4 karşılaştırma, S5 uyarı işaretleri. Jira sprint adlarındaki S1, S2 ile karıştırılmamalı.
Kullanıldığı yer: `frontend/src/screens/`. İlk sprint: Tasarım.

### Senaryo
Ad verilmiş müdahale listesi. BASELINE senaryosunda müdahale yoktur.
Kullanıldığı yer: `domain/scenario.py`, `scenario.json`. İlk sprint: Tasarım.

### SHA-256
Dosya içeriğinden hesaplanan parmak izi. Dosyada tek karakter değişse parmak izi de değişir.
Kullanıldığı yer: `manifest.json`, `network/copy_manager.py`. İlk sprint: 1.

### Soğuk başlangıç
Sistemin ilk açılışı ve bu sırada gerekli verilerin denetlenmesi.
Kullanıldığı yer: `orchestration/system_status.py`, `frontend/src/App.jsx`. İlk sprint: 2.

### Stub
Gerçek iş yapmadan hazır örnek dönen sahte uç. Gerçek servis gelince kalkar.
Kullanıldığı yer: `api/samples.py`, `api/routes/`. İlk sprint: 2.

### SUMO
Açık kaynaklı trafik simülatörü. Her aracı tek tek hareket ettirir. Projede 1.28.0 sürümü kullanılır.
Kullanıldığı yer: `sumo/`, Docker imajları. İlk sprint: 1.

### Temel ağ
Pilot bölgenin bugünkü yol ağı: `base.net.xml`. Normal kullanımda hiç değişmez.
Kullanıldığı yer: `auris-data/base_network/`. İlk sprint: 1.

### TH1–TH7
HLD'deki tasarım hedefleri. İlk sprint: Tasarım. Kullanıldığı yer: kod yorumları, ekip notları.

| Kod | Hedef |
|---|---|
| TH1 | Sıfır maliyet, açık kaynak |
| TH2 | Senaryo en çok 3 etkileşimle kurulur |
| TH3 | Temel ağ değişmez, parmak iziyle denetlenir |
| TH4 | Koşu 180 sn, çizim 3 sn, hata 2 sn içinde |
| TH5 | Linux ve Windows'ta tek komutla kurulum |
| TH6 | Modelin gerçeğe uyumu (GEH ve OD benzerliği); `demand.md` notu aynı kodu "denetlenebilirlik" için kullanıyor (doğrulanamadı) |
| TH7 | Durum tutan tek servis mesaj kuyruğu |

### Uç
Sunucunun cevap verdiği adres (endpoint), örneğin `GET /api/network`.
Kullanıldığı yer: `api/routes/`. İlk sprint: 1.

### Worker
Kuyruktan iş alıp SUMO'yu çalıştıracak servis. Aynı anda tek iş yapar.
Kullanıldığı yer: `auris-worker`, `simulation/`. İlk sprint: 1.

### Yol hapsi
Çalıştırılan programın yalnızca izin verilen klasörlere erişebilmesi; `../` ile dışarı çıkan yollar reddedilir.
Kullanıldığı yer: `sumo/cli.py`. İlk sprint: 2.

### zero_run
En az bir saat süren sıfır sayım dizisi. Cihaz arızası kabul edilir ve atılır.
Kullanıldığı yer: `demand/cleaning.py`. İlk sprint: 2.
