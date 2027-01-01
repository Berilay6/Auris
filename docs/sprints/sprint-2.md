# Sprint 2 özeti: Altyapı Parçaları

Bu belge, Sprint 2'deki işlerin çoğunda çalışmamış bir ekip üyesinin projeyi
bu sprintin sonundaki hâliyle anlaması için yazıldı.

- **Jira sprinti:** `S2 - Altyapı Parçaları`, planlanan tarih 1–13 Aralık 2026
- **Belgenin dayandığı durum:** `sprint-2` dalı, commit `4c07efa`; Jira ve testler 1 Ocak 2027
- **Önceki sprint:** `docs/sprints/sprint-1.md` yazılmamış. Bu yüzden Sprint 1'den kalan parçalar burada kısaca anlatılır.
- **İşaret:** "(doğrulanamadı)" yazan bilgiler için depoda ya da Jira'da kanıt bulunamadı.
- Terimlerin açıklaması: [ortak sözlük](../glossary.md)

## 1. Sprint özeti

**Jira'daki hedef:** "Harita backend'den (/api/network) yükleniyor ve
yol/kavşak seçilebiliyor; senaryo kopya mekanizması çalışıyor (temel ağ
değişmiyor, R5); API sözleşmesi ve sahte uçlar hazır; NYC sayım verisi saatlik
profile dönüştü; tüm SUMO çağrıları tek güvenli adaptörden geçiyor."

**Kısa sonuç:** Parçaların hepsi yazıldı ve testleri geçiyor, ama çoğu henüz
birbirine bağlı değil. Bugün uçtan uca çalışan tek akış haritadır: tarayıcı, yol
ağını sunucudan alıp çizer. Simülasyon başlatmak henüz mümkün değil; bu Sprint
3'ün işi.

| Hedef | Durum | Açıklama |
|---|---|---|
| Harita backend'den yükleniyor | Ulaşıldı | `GET /api/network`, 101 yol ve 57 kavşak |
| Yol seçilebiliyor | Ulaşıldı | Tıklanan yolun adı, kimliği, şerit sayısı ve hız limiti görünüyor |
| Kavşak seçilebiliyor | **Ulaşılmadı** | Kavşaklar çiziliyor ama tıklanamıyor. İş, SCRUM-36 ile Sprint 3'te |
| Senaryo kopya mekanizması | Ulaşıldı | Kopya oluşturuluyor, temel ağ değişmiyor. Kopyaya müdahale uygulamak Sprint 3'te |
| API sözleşmesi ve sahte uçlar | Ulaşıldı | 13 uç: 3'ü gerçek, 10'u sahte. Ekip onayının Jira kaydı yok (bölüm 8) |
| NYC sayımları saatlik profile dönüştü | Ulaşıldı | 101 yolun 16'sı için sayım var |
| Tüm SUMO çağrıları tek adaptörden | Büyük ölçüde | Ağı bir kez kuran çevrimdışı komutlar bilinçli istisna |

**Görevler:** 15 görevin 2'si `Tamam`, 13'ü `İNCELEMEDE`; başlanmamış görev yok.
"İncelemede" görevlerin kodu `sprint-2` dalında duruyor, ama Jira'da inceleme
veya onay yorumu yok. Sprint Jira'da hâlâ açık ve işlerin bir kısmı planlanan
bitişten sonra, 27 Aralık'a kadar tamamlandı.

| Görev | Başlık | Sorumlu | Durum | Tek satırda sonuç |
|---|---|---|---|---|
| SCRUM-16 | Kurulumu ekibin diğer bilgisayarlarında test etme | Beril | Tamam | README'de kurulum adımları var; hangi bilgisayarlarda denendiği kayıtlı değil |
| SCRUM-21 | Yol ağını haritada çizme ve yol seçimi | Duygu | Tamam | 101 yol çiziliyor, tıklanan yolun bilgisi görünüyor |
| SCRUM-24 | Güvenli SUMO CLI adaptörü | Kaan | İncelemede | SUMO programları tek, denetimli bir fonksiyondan çalışıyor |
| SCRUM-25 | Alan modeli sınıfları | Beril | İncelemede | Senaryo, müdahale, iş, sonuç gibi kavramların ortak tanımı |
| SCRUM-26 | scenario_store ve job_store | Duygu | İncelemede | Senaryo ve iş kayıtları JSON dosyası olarak saklanabiliyor |
| SCRUM-27 | Frontend API modülleri | Kaan | İncelemede | Arayüzün sunucuyla konuşacağı 10 fonksiyon ve ilk frontend testleri |
| SCRUM-28 | NYC Traffic Counts verisini temizleme | Duygu | İncelemede | 10.918 ham satırdan 10.742 temiz satır, 16 yola eşlendi |
| SCRUM-29 | API sözleşmesi ve sahte uçlar | Kaan | İncelemede | `docs/api/openapi.md` ve örnek yanıt dönen 10 uç |
| SCRUM-30 | Bootstrap'ı modüle taşıma | Yankı | İncelemede | Temel ağ tek komutla kuruluyor, kimlik kartı `manifest.json` |
| SCRUM-31 | GET /api/network ve sistem durumu | Yankı | İncelemede | Ağ ve sistem durumu sunucudan okunuyor |
| SCRUM-32 | copy_manager ve R5 testi | Yankı | İncelemede | Her senaryoya ayrı ağ kopyası, temel ağ korunuyor |
| SCRUM-33 | Haritayı /api/network'ten yükleme | Yankı | İncelemede | Statik ağ dosyası kalktı; ilk çizim 522 ms ölçüldü |
| SCRUM-34 | Saatlik hacim profili | Beril | İncelemede | Her sayılan yol için 24 saatlik ortalama araç sayısı |
| SCRUM-35 | edgedata çıktısı ayrıştırıcı | Beril | İncelemede | SUMO sonuç dosyası güvenli okunuyor |
| SCRUM-37 | "Kurulum gerekli" ekranı, durum göstergesi, lisans atfı | Beril | İncelemede | Ağ hazır değilse harita yerine yönlendirme ekranı açılıyor |

## 2. Büyük resim

AURIS, "bu yolu tek yön yapsak trafik ne olurdu?" gibi soruları yanıtlamak için
yapılıyor. Kullanıcı haritada bir değişiklik (müdahale) seçecek, sistem bunu
açık kaynaklı trafik simülatörü **SUMO** ile deneyecek ve sonucu bugünkü durumla
karşılaştıracak. Pilot bölge Manhattan'da Midtown East'tir (Park Ave – 3rd Ave,
E 49th – E 61st St).

Sistem dört Docker servisinden ve bir veri klasöründen oluşur. Docker servisi,
programı gerekli her şeyle birlikte paketlenmiş hâlde çalıştıran kutudur.

```mermaid
flowchart LR
    U["Tarayıcı"]

    subgraph FE["auris-frontend"]
        UI["Harita ekranı<br/>S2: yol ağı, yol seçimi,<br/>kurulum ekranı"]
        APIJS["API modülleri<br/>S2: 10 fonksiyon"]
    end

    subgraph BE["auris-backend"]
        REAL["Gerçek uçlar<br/>S2: /api/network, /api/system/status"]
        STUB["Sahte uçlar<br/>S2: senaryo, simülasyon, iş, sonuç"]
        PARTS["Hazır ama bağlı olmayan parçalar<br/>S2: depolar, ağ kopyası,<br/>SUMO adaptörü, sonuç okuyucu"]
        CLI["Hazırlık komutları<br/>S2: ağ kurulumu, sayım temizleme, profil"]
    end

    B["auris-broker<br/>iş kuyruğu (Valkey)"]
    W["auris-worker<br/>şimdilik yalnızca ping"]
    D[("auris-data klasörü<br/>base_network, demand,<br/>scenarios, jobs, results")]

    U --> UI --> APIJS -->|"/api"| REAL
    APIJS -.->|"ekranlar henüz çağırmıyor"| STUB
    REAL -->|okur| D
    REAL -->|"ayakta mı?"| B
    CLI -->|yazar| D
    STUB -.->|Sprint 3| PARTS
    PARTS -.->|Sprint 3| D
    BE -.->|"iş gönderir, Sprint 3"| B
    B -.->|Sprint 3| W
    W -.->|"SUMO sonuçları, Sprint 3"| D
```

Düz çizgiler bugün çalışan, kesik çizgiler henüz kurulmamış veya kullanılmayan
bağlantılardır. "S2" ile başlayan satırlar bu sprintte eklendi veya değişti.

| Parça | Görevi | Bu sprintte ne değişti |
|---|---|---|
| `auris-frontend` | Tarayıcıda açılan ekran (React + Leaflet). `/api` ile başlayan istekleri sunucuya iletir | Harita verisi sunucudan geliyor; açılışta sistem durumu denetleniyor |
| `auris-backend` | İstekleri karşılayan sunucu (FastAPI) | Gerçek ve sahte uçlar, alan modeli, depolar, veri hazırlama komutları |
| `auris-broker` | Simülasyon işlerinin sıraya girdiği kuyruk (Valkey) | Değişmedi; durumu artık arayüzde görünüyor |
| `auris-worker` | SUMO'yu çalıştıracak işçi (Celery) | Değişmedi; hâlâ yalnızca `ping` deneme görevi var |
| `auris-data/` | Veritabanı yerine kullanılan klasör | `manifest.json`, `counts_clean.*`, `volume_profile.json` eklendi |

**Bugün sayfa açılınca ne oluyor?**

1. Arayüz `GET /api/system/status` ile temel ağın hazır olup olmadığını sorar.
2. Ağ sağlamsa harita ekranı açılır. Eksik veya bozuksa "Kurulum gerekli" ekranı gelir.
3. Harita ekranı `GET /api/network` ile yolları ve kavşakları alıp çizer.
4. Kullanıcı bir yola tıklarsa bilgileri bir kutuda görünür.

**Sayım verisi nasıl hazırlanıyor?** Bu akış ekrandan değil, komutla çalışır:

`atvc_pilot_raw.csv` (ham sayım) → `counts_clean.csv` (temiz, yola eşlenmiş) →
`volume_profile.json` (yol başına saatlik araç sayısı)

## 3. Task'lar tek tek

Sıralama konuya göredir. Her başlıktaki bağlantı Jira görevine gider; devir notu
görevin yorumlarındadır.

### 3.1 Ortak temel

#### SCRUM-25: Alan modeli sınıfları ([Jira](https://auris-traffic-sim.atlassian.net/browse/SCRUM-25?focusedCommentId=10044))

**Ne içindi?** Sunucu, dosya depoları ve işçi aynı kavramları (senaryo,
müdahale, iş, sonuç) aynı biçimde kullansın diye. Alan modeli, bu kavramların
koddaki ortak tanımıdır.

**Ne yapıldı?** `backend/auris/domain/` altında ağ, müdahale (6 tip), senaryo,
zaman aralığı, simülasyon işi ve sonuç modelleri yazıldı. Hatalı veri (bilinmeyen
alan, aralık dışı şerit sayısı gibi) model oluşurken reddedilir. Müdahale sınırları
`config/interventions.yaml` dosyasındadır.

**Ana kararlar**
- İş durumları yalnızca PENDING → RUNNING → COMPLETED veya FAILED sırasıyla değişir. Böylece bitmiş bir iş yanlışlıkla yeniden başlamış görünmez.
- Her iş, oluşturulduğu andaki müdahalelerin ve ağ parmak izinin kopyasını taşır. Sonucun hangi girdiyle üretildiği sonradan da görülebilir.
- Veri yoksa `null` yazılır, 0 yazılmaz. "Ölçülmedi" ile "sıfır" karışmasın diye.

**Sonraki işler bilmeli:** Dosyaya ve API'ye `model.to_json_dict()` ile yazılır,
durum yalnızca `transition()` ile değişir. Sınırlar daraltılırsa eski kayıtlar
açılamaz (bölüm 8).

#### SCRUM-26: Senaryo ve iş depoları ([Jira](https://auris-traffic-sim.atlassian.net/browse/SCRUM-26?focusedCommentId=10084))

**Ne içindi?** Veritabanı olmadan senaryoları ve işleri saklamak için.

**Ne yapıldı?** `ScenarioStore` `scenario.json` dosyasını, `JobStore` `job.json`
dosyasını okuyup yazar. Yazma işlemi atomiktir: elektrik kesilse bile dosya ya eski
ya yeni hâliyle kalır, yarım kalmaz.

**Ana kararlar**
- Aktif (açık olan) senaryo dosyada değil, sunucunun belleğinde tutulur. Sunucu yeniden başlarsa temel harita gösterilir.
- `job.json` dosyasını sunucu oluşturur, sonrasını işçi yazar. Jira açıklaması farklı söylüyor; geçerli olan koddur.

**Sonraki işler bilmeli:** Depoları henüz hiçbir uç kullanmıyor. Bağlarken yeni
senaryo için ayrıca `set_active()` çağrılmalı ve `NotFoundError` 404'e çevrilmeli.

#### SCRUM-24: Güvenli SUMO adaptörü ([Jira](https://auris-traffic-sim.atlassian.net/browse/SCRUM-24?focusedCommentId=10043))

**Ne içindi?** SUMO ayrı programlardan oluşur ve kodumuz onları dışarıdan
çalıştırır. Kullanıcı girdisinin zararlı bir komuta dönüşmemesi için bu çağrıların
tek, denetimli bir yerden geçmesi gerekiyordu.

**Ne yapıldı?** `run_tool()` yalnızca 4 programı (`netconvert`, `od2trips`,
`duarouter`, `sumo`) çalıştırır. Komut satırı kabuğu kullanmaz, izinli klasörlerin
dışını reddeder, süre dolunca programı durdurup yarım dosyaları siler ve çıktıyı
`jobs/<id>/logs/` altına yazar.

**Ana kararlar**
- Bir işin toplam süresi en çok 180 saniyedir, `duarouter` ve `sumo` bu süreyi paylaşır.
- Başarısız bir koşu kendiliğinden yeniden denenmez; aynı girdi aynı hatayı verir.
- Ağı kuran çevrimdışı komutlar bu adaptörün dışındadır.

**Sonraki işler bilmeli:** `auris.sumo.tools` kullanılır. `duarouter.duarcfg` ve
`od2trips.od2tcfg` boş olduğu için şimdilik `config=None` verilmelidir. Süre
dolunca, program çalışırken değişen bütün dosyalar silinir; işçi `job.json`'u
program başlamadan önce güncellemelidir.

### 3.2 Yol ağı

#### SCRUM-30: Temel ağın tek komutla kurulması ([Jira](https://auris-traffic-sim.atlassian.net/browse/SCRUM-30?focusedCommentId=10079))

**Ne içindi?** OpenStreetMap haritasını indirip SUMO ağına çevirme adımlarını tek
modülde toplamak ve sonucun tekrar üretilebilir olmasını sağlamak için.

**Ne yapıldı?** `python -m auris.cli.bootstrap_network` haritayı indirir, ağı
üretir ve `manifest.json` yazar. Manifest; verinin kaynağını, tarihini, program
sürümlerini ve ağın SHA-256 parmak izini tutan kimlik kartıdır. Ağın kendisi
değişmedi: 101 yol, 57 kavşak.

**Ana kararlar**
- Dosyalar zaten varsa `--force` olmadan hiçbir şeye dokunulmaz.
- Resmî parmak izi `manifest.json` içindeki `base_network.sha256` değeridir.

**Sonraki işler bilmeli:** İndirme komutu OSMnx kütüphanesini ister; bu kütüphane
Docker imajlarında yoktur. Yerel `.osm` dosyasından internetsiz yeniden üretim
için `python -m auris.cli.build_base_network --force` kullanılır.

#### SCRUM-31: Ağ ve sistem durumu uçları ([Jira](https://auris-traffic-sim.atlassian.net/browse/SCRUM-31?focusedCommentId=10080))

**Ne içindi?** Harita verisini sunucudan vermek ve eksik veride çökmek yerine
sorunu söylemek için.

**Ne yapıldı?** `GET /api/network` yolları ve kavşakları GeoJSON (harita verisi
biçimi) olarak döner; sonuç bellekte tutulduğu için hızlıdır. `GET
/api/system/status` ağın, talep dosyalarının, kuyruğun ve diskin durumunu bildirir.
Ağ yoksa veya parmak izi tutmuyorsa sunucu çalışmaya devam eder, `/api/network`
503 döner.

**Ölçüm (devir notu):** 62.717 bayt, sıkıştırılmış 10.654 bayt; ilk yanıt 9,73 ms.

**Sonraki işler bilmeli:** Durum ucu sürekli sorgulanmamalıdır, her çağrıda ağ
dosyasının parmak izini hesaplar. `breakerOpen` şimdilik hep `false` döner.

#### SCRUM-32: Senaryo başına ağ kopyası ([Jira](https://auris-traffic-sim.atlassian.net/browse/SCRUM-32?focusedCommentId=10081))

**Ne içindi?** Bir senaryodaki değişikliğin bugünkü ağı veya başka bir senaryoyu
bozmaması için (R5).

**Ne yapıldı?** `CopyManager`, temel ağın parmak izini doğrular ve senaryonun
klasörüne `modified.net.xml` kopyasını yazar. Kopya her seferinde baştan üretilir,
böylece eski değişiklikler birikmez.

**Sonraki işler bilmeli:** Kopyaya müdahale uygulamak henüz yok; müdahale listesi
doluysa `NotImplementedError` verir. Sprint 3'teki ilk müdahaleler buraya bağlanacak.

### 3.3 API ve arayüz

#### SCRUM-29: API sözleşmesi ve sahte uçlar ([Jira](https://auris-traffic-sim.atlassian.net/browse/SCRUM-29?focusedCommentId=10085))

**Ne içindi?** Arayüz ve sunucu aynı anda geliştirilebilsin diye. Sözleşme, hangi
adrese ne gönderilip ne alınacağını yazan belgedir: [docs/api/openapi.md](../api/openapi.md).

**Ne yapıldı?** 13 uç tanımlandı. Bunların 10'u **stub**, yani sahte uçtur: isteği
denetler ve hazır örnek döner, ama hiçbir şey kaydetmez ve SUMO başlatmaz. 17 hata
kodu tek katalogda toplandı.

**Ana kararlar**
- Yanlış istek 400, olmayan kayıt 404, uygun olmayan durum 409, hazır olmayan sunucu 503 döner.
- Başarısız simülasyon bir HTTP hatası değildir: iş sorgusu 200 döner, `error` alanı doludur.
- Arayüz kararını `code` alanına göre verir, mesaj metnine göre değil. Metinler İngilizcedir.
- HLD'den farklı olarak her saat aralığının kendi temel (müdahalesiz) koşusu olur. Yalnızca aynı saatler karşılaştırılabilir.

**Sonraki işler bilmeli:** Sözleşme değişirse belge, uç, `test_openapi_contract.py`
ve `errorCodes.js` birlikte güncellenir. Gerçek servis gelince `samples.py`
içindeki örnekler silinir.

#### SCRUM-27: Frontend API modülleri ([Jira](https://auris-traffic-sim.atlassian.net/browse/SCRUM-27?focusedCommentId=10086))

**Ne içindi?** Ekranlar sunucuya doğrudan değil, adı belli fonksiyonlarla istek
atsın diye.

**Ne yapıldı?** Ağ, senaryo, iş ve sonuç için 10 fonksiyon yazıldı. Hata olunca
sunucunun verdiği gerekçe kaybolmadan ekrana ulaşıyor. İlk frontend testleri ve
bunları çalıştıran `auris-frontend-tests` servisi eklendi.

**Ana karar:** Gece seçeneği 22:00–00:00 yerine 21:00–23:00 oldu, çünkü zaman
aralığı gece yarısına değemez.

**Sonraki işler bilmeli:** Ekranlar bugün 10 fonksiyondan yalnızca ikisini
kullanıyor (`getNetwork`, `getSystemStatus`).

#### SCRUM-21: Yolları çizme ve seçme ([Jira](https://auris-traffic-sim.atlassian.net/browse/SCRUM-21?focusedCommentId=10078))

**Ne içindi?** SUMO ağını haritada göstermek ve yol seçebilmek için.

**Ne yapıldı?** 101 yol çiziliyor; fareyle üzerine gelinen yol turuncu, seçilen yol
mavi oluyor. Sprint 1'de depoya yalnızca bir yama dosyası girmişti; çalışan kod bu
sprintte eklendi.

**Ana karar:** Seçim yalnızca SUMO katmanından yapılır, çünkü OpenStreetMap yol
kimlikleri ile SUMO yol kimlikleri farklıdır.

**Sonraki işler bilmeli:** SCRUM-36, kavşak seçimini `onElementSelect` ve `type`
alanı üzerine kurmalıdır.

#### SCRUM-33: Haritayı sunucudan yükleme ([Jira](https://auris-traffic-sim.atlassian.net/browse/SCRUM-33?focusedCommentId=10089))

**Ne içindi?** Haritanın depodaki eski bir dosyayı değil, sistemin gerçekten
kullandığı ağı göstermesi için.

**Ne yapıldı?** Ağ `useNetwork` ile bir kez yükleniyor, kavşaklar küçük noktalar
olarak çiziliyor. Sunucu cevap vermezse haritada açıklama ve "Tekrar dene" düğmesi
çıkıyor. `frontend/public/network.geojson` silindi.

**Ölçüm (devir notu):** ilk açılışta 522 ms, sonraki açılışlarda 63–75 ms; hedef
en çok 3 saniye (R14). Ölçüm yolların çizimini kapsar, arka plan haritasını
kapsamaz. Ölçümün yapıldığı bilgisayar yazılmamış.

**Sonraki işler bilmeli:** Yeni harita katmanları ağı yeniden istemez, ekranın
verdiği `sumoNetwork` verisini kullanır.

#### SCRUM-37: Kurulum ekranı, durum göstergesi, lisans atfı ([Jira](https://auris-traffic-sim.atlassian.net/browse/SCRUM-37?focusedCommentId=10082))

**Ne içindi?** Ağ hazır değilken boş harita göstermek yerine kullanıcıya ne
yapacağını söylemek ve veri kaynaklarının lisansını göstermek için.

**Ne yapıldı?** Açılışta sistem durumu denetleniyor. Duruma göre harita, "Kurulum
gerekli" veya "Sunucuya ulaşılamıyor" ekranı açılıyor. Haritada OpenStreetMap ve NYC
Open Data atfı ile sistem durumu göstergesi var.

**Ana karar:** Durum yalnızca açılışta ve "Tekrar dene" ile okunur. Gösterge bu
yüzden canlı değildir.

**Sonraki işler bilmeli:** Sarı "talep hazır değil" bandı, `od_matrix.json`,
`trips.xml` ve `routes.rou.xml` üretilene kadar görünür. Bu beklenen bir durumdur;
SCRUM-34'ün dosyası bu bandı kaldırmaz.

#### SCRUM-16: Kurulumu diğer bilgisayarlarda deneme ([Jira](https://auris-traffic-sim.atlassian.net/browse/SCRUM-16))

**Ne içindi?** Sistemin yalnızca bir kişinin bilgisayarında çalışmadığından emin
olmak için (R16).

**Ne yapıldı?** README'deki kurulum bölümü ve `scripts/bootstrap.*` betikleri
hazır; ikisi de Sprint 1'de SCRUM-15 ile eklendi. Bu görevin commit'i ve devir notu
yok. "En az 3 bilgisayarda 4 servis healthy" ölçütünün sonucu kayıtlı değil
(doğrulanamadı).

### 3.4 Trafik verisi ve sonuçlar

#### SCRUM-28: Sayım verisini temizleme ([Jira](https://auris-traffic-sim.atlassian.net/browse/SCRUM-28?focusedCommentId=10088))

**Ne içindi?** New York'un trafik sayımlarını güvenilir hâle getirmek ve her
sayım noktasını ağımızdaki doğru yola bağlamak için.

**Ne yapıldı?** Altı temizleme kuralı uygulanıyor. Gerçek veride yalnızca biri
satır attı: en az bir saat süren sıfır dizileri (cihaz arızası), 176 satır. 15 sayım
noktası 16 yola eşlendi.

**Ana kararlar**
- Eşlemede önce yön, sonra mesafe dikkate alınır. Park Avenue'da en yakın çizgi çoğu zaman ters yöndedir.
- Tek tük sıfırlar kalır; gece saatlerinde gerçekten araç geçmemiş olabilir.

**Sonraki işler bilmeli:** `volume` sütunu **15 dakikadaki** araç sayısıdır. Devir
notuna göre 15 noktanın 14'ünün verisi 2009–2019 arasındandır.

#### SCRUM-34: Saatlik hacim profili ([Jira](https://auris-traffic-sim.atlassian.net/browse/SCRUM-34?focusedCommentId=10090))

**Ne içindi?** "Bu yoldan sabah 8'de ortalama kaç araç geçer?" sorusunu
yanıtlamak için. Trafik talebi modeli ve doğrulama bunu kullanacak.

**Ne yapıldı?** Sayılan her yol için tüm günler, hafta içi ve hafta sonu ayrı ayrı
24 saatlik değer üretiliyor. 16 yolun 13'ünde 24 saat de dolu, 3'ünde yalnızca birkaç
saat var.

**Ana kararlar**
- Aynı yoldaki iki sayım noktası toplanmaz, ortalaması alınır; ikisi de aynı araçları sayar.
- Hiç ölçülmemiş saat `null` olur. Eksik çeyrek saat tahminle doldurulur ve `estimated` ile işaretlenir.

**Dikkat:** Tüm günler listesinde 07–09 arasının en yoğun yolu (`1106471568#0`,
2972 araç) yalnızca 3 ölçüme dayanıyor ve tahmini olarak işaretli.

**Sonraki işler bilmeli:** Dosya yalnızca `load_volume_profile()` ile okunur. Birim
**saatteki** araç sayısıdır.

#### SCRUM-35: SUMO sonuç okuyucusu ([Jira](https://auris-traffic-sim.atlassian.net/browse/SCRUM-35?focusedCommentId=10077))

**Ne içindi?** SUMO'nun yol bazlı sonuç dosyasını (`edgedata-output.xml`) güvenle
okuyup ölçümlere çevirmek için. Isı haritası ve metrikler buna dayanacak.

**Ne yapıldı?** `parse_edgedata()` dosyayı parça parça okur. Dosya eksik, kesik veya
bozuksa yarım sonuç vermez, `OutputParseError` fırlatır. Zararlı XML içeriğini
reddeder. 24 aralıklık örnek dosya ortanca 104 ms'de okundu (devir notu).

**Ana karar:** Eksik değer `None` olur, 0 olmaz. Araçların neredeyse durduğu
yollarda SUMO seyahat süresi yazmaz; bu yollar ortalamadan sessizce düşerse
tıkanıklık olduğundan az görünür.

**Sonraki işler bilmeli:** `metrics.py` henüz boş; okuyucuyu çağıran kod yok.

### 3.5 Görev numarası taşımayan işler

| Commit | Ne yapıldı |
|---|---|
| `2f6ed3e` | Ekip notları düzenlendi; SCRUM-7 kararları `docs/` altından auris-notes'a taşındı, iki eski belge silindi |
| `4c07efa` | `/auris-task` akışının sonu netleşti: önce `/note`, sonra tek commit, sonra devir notu |

## 4. Dosya haritası

Sprint 1'in son commit'i (`994d4bf`) ile `4c07efa` arasındaki değişiklikler.
Test dosyaları bölüm 5'tedir.

### Backend (`backend/auris/`)

| Dosya | Ne işe yarar | Neden yazıldı | Task |
|---|---|---|---|
| `domain/base.py` | Modellerin ortak tabanı, JSON ve kimlik kuralları | Her yerde aynı biçim kullanılsın | SCRUM-25 |
| `domain/network.py`, `demand.py`, `scenario.py`, `intervention.py` | Ağ, zaman aralığı, senaryo ve müdahale tanımları | Ortak kavramlar | SCRUM-25 |
| `domain/job.py` | Simülasyon işi ve durum geçişleri | Geçersiz durum değişmesin | SCRUM-25 |
| `domain/result.py` | Simülasyon sonucu ve uyarılar | Arayüze gidecek sonucun biçimi | SCRUM-25, 29 |
| `domain/__init__.py` | Dışa açılan adlar ve dosya adı sabitleri | Tek içe aktarma noktası | SCRUM-25, 29 |
| `storage/scenario_store.py`, `storage/job_store.py` | Senaryo ve iş kayıtlarını okur, yazar | Veritabanı yerine dosya kullanılıyor | SCRUM-26 |
| `storage/layout.py` | Veri klasörü yolları (iki metot eklendi) | Kayıtları listelemek için | SCRUM-26 |
| `core/errors.py` | `NotFoundError` | "Kayıt yok" ile "kimlik hatalı" ayrılsın | SCRUM-26 |
| `core/config.py`, `core/logging.py` | Süre sınırı ayarı; iş kimliği taşıyan log | Süre değiştirilebilsin, loglar işe bağlansın | SCRUM-24 |
| `sumo/cli.py` | SUMO programlarını güvenle çalıştırır | Tek denetimli giriş | SCRUM-24 |
| `sumo/tools.py` | Her program için kısa çağrı fonksiyonu | Varsayılan ayar ve süreler tek yerde dursun | SCRUM-24 |
| `network/bootstrap.py` | Haritayı indirir, ağı ve manifesti üretir | Kurulum tek modülde toplansın | SCRUM-30 |
| `cli/bootstrap_network.py`, `cli/build_base_network.py` | Kurulum komutları (indirerek; yerel dosyadan) | Tek komutla kurulum | SCRUM-30 |
| `network/copy_manager.py` | Senaryo başına ağ kopyası | Temel ağ değişmesin | SCRUM-32 |
| `network/geojson_exporter.py` | SUMO ağını harita biçimine çevirir; kavşaklar eklendi | `/api/network` verisi | SCRUM-31 |
| `cli/export_geojson.py` | Elle inceleme için GeoJSON dosyası yazar | `--output` zorunlu oldu, silinen dosya geri gelmesin | SCRUM-33 |
| `orchestration/system_status.py` | Ağ, talep, kuyruk ve disk denetimi | Eksik veri açılışta anlaşılsın | SCRUM-31 |
| `api/main.py` | Uygulamayı kurar, açılış denetimini yapar | Uçlar ve hata yakalayıcılar bağlansın | SCRUM-29, 31 |
| `api/deps.py` | Uçlara veri klasörü yolunu verir | Testte geçici klasör kullanılabilsin | SCRUM-31 |
| `api/routes/network.py`, `api/routes/health.py` | Gerçek uçlar | Harita ve durum bilgisi | SCRUM-31 |
| `api/routes/scenarios.py`, `simulate.py`, `jobs.py`, `results.py` | Sahte uçlar | Arayüz gerçek servisi beklemesin | SCRUM-29 |
| `api/samples.py` | Sahte uçların örnek verisi (**geçici**) | Başarı ve hatalar denenebilsin | SCRUM-29 |
| `api/error_handlers.py`, `api/schemas/errors.py` | Hata kataloğu ve tek hata biçimi | Her hata aynı biçimde dönsün | SCRUM-29, 31 |
| `api/schemas/scenario.py`, `intervention.py`, `job.py`, `network.py` | İstek ve yanıt biçimleri | Hatalı istek işlenmeden reddedilsin | SCRUM-29, 31 |
| `demand/cleaning.py`, `cli/prepare_demand.py` | Sayımları temizler, yollara eşler; komutu | Güvenilir sayım verisi | SCRUM-28 |
| `demand/volume_profile.py`, `cli/build_volume_profile.py` | Saatlik profil hesabı; komutu | Talep modeli ve doğrulama girdisi | SCRUM-34 |
| `analysis/parsers/edgedata_parser.py` | SUMO sonuç dosyasını okur | Metriklerin temeli | SCRUM-35 |

### Bağımlılıklar

| Dosya | Ne işe yarar | Neden değişti | Task |
|---|---|---|---|
| `backend/requirements/base.txt` | Her iki imajdaki kütüphaneler | `PyYAML` (ayar dosyaları), `defusedxml` (güvenli XML) | SCRUM-25, 35 |
| `backend/requirements/api.txt` | Yalnızca sunucu imajı | `pandas` (sayım temizleme) | SCRUM-28 |

### Ayarlar (`config/`)

| Dosya | Ne işe yarar | Neden yazıldı | Task |
|---|---|---|---|
| `interventions.yaml` | Müdahale sınırları: şerit 1–6, hız 10–120 km/h | Sınırlar koda gömülmesin | SCRUM-25 |
| `sumo/od2trips.od2tcfg` | **Boş** yer tutucu | Talep görevi dolduracak | SCRUM-24 |
| `sumo/sumo.sumocfg.template` | SUMO koşu ayarı şablonu | Log satırı kaldırıldı, logu adaptör yazıyor | SCRUM-24 |

### Veri (`auris-data/`)

| Dosya | Ne işe yarar | Nasıl üretilir | Task |
|---|---|---|---|
| `base_network/manifest.json` | Temel ağın kimlik kartı (Git'te) | `bootstrap_network` veya `build_base_network` | SCRUM-30 |
| `demand/counts_clean.csv`, `counts_clean.meta.json` | Temiz sayımlar ve temizleme raporu (Git'te **değil**) | `prepare_demand` | SCRUM-28 |
| `demand/volume_profile.json` | Yol başına saatlik hacim (Git'te **değil**) | `build_volume_profile` | SCRUM-34 |

Talep dosyaları Git'te olmadığı için herkes kendi bilgisayarında üretir. Önce
`scripts/scrum8_explore.py` ham veriyi indirir, sonra şu iki komut çalıştırılır:

```sh
docker compose run --rm --no-deps auris-backend python -m auris.cli.prepare_demand
docker compose run --rm --no-deps auris-backend python -m auris.cli.build_volume_profile
```

### Dağıtım ve depo ayarları

| Dosya | Ne işe yarar | Neden değişti | Task |
|---|---|---|---|
| `docker-compose.yml` | Servis tanımları | `auris-frontend-tests` servisi eklendi | SCRUM-27 |
| `.gitignore`, `.gitattributes` | Git kuralları | `manifest.json` Git'te tutulsun, satır sonu değişmesin | SCRUM-30 |
| `.vscode/settings.json` | VS Code terminali `.env` dosyasını kullansın | Alan modeli commit'iyle geldi; nedeni yazılmamış | SCRUM-25 |

`deploy/` klasöründe değişiklik olmadı.

### Frontend (`frontend/`)

| Dosya | Ne işe yarar | Neden yazıldı | Task |
|---|---|---|---|
| `src/App.jsx` | Açılış kapısı: harita mı, kurulum ekranı mı | Eksik veriyle harita açılmasın | SCRUM-37 |
| `src/screens/SetupRequiredScreen.jsx` | "Kurulum gerekli" ve "Sunucuya ulaşılamıyor" ekranı | Kullanıcı ne yapacağını bilsin | SCRUM-37 |
| `src/screens/MapDashboardScreen.jsx` | Ana harita ekranı | Ağ ve durum bilgisi bağlandı | SCRUM-33, 37 |
| `src/hooks/useSystemStatus.js`, `useNetwork.js` | Durumu ve ağı bir kez yükler | Yükleme mantığı tek yerde dursun | SCRUM-37, 33 |
| `src/api/client.js` | Ortak istek fonksiyonları | `del` eklendi, hata gerekçesi korunuyor | SCRUM-27 |
| `src/api/networkApi.js`, `scenarioApi.js`, `jobApi.js`, `resultApi.js` | Sunucu uçlarının fonksiyonları | Ekranlar adresleri bilmesin | SCRUM-27 |
| `src/constants/errorCodes.js` | Hata kodları | Kodlar elle yazılmasın | SCRUM-27 |
| `src/constants/timeWindows.js` | Dört saat aralığı | Sunucunun beklediği biçim | SCRUM-27 |
| `src/constants/systemStatus.js`, `mapConfig.js` | Durum metinleri; harita ayarı ve lisans atfı | Metinler tek kaynaktan gelsin | SCRUM-37 |
| `src/components/map/SumoNetworkLayer.jsx`, `EdgeInfoBox.jsx` | Yolları çizer; seçilen yolun kutusu | Yol seçimi | SCRUM-21, 33 |
| `src/components/map/JunctionLayer.jsx`, `NetworkStatusOverlay.jsx` | Kavşak noktaları; yükleniyor/hata kutusu | Ağın tamamı ve hatalar görünsün | SCRUM-33 |
| `src/components/map/NetworkMap.jsx`, `OsmNetworkLayer.jsx` | Katmanları birleştirir; arka plan haritası | Katman sırası, altlık tıklanamaz | SCRUM-21, 33, 37 |
| `src/components/common/SystemStatusBadge.jsx`, `DemandWarningBanner.jsx`, `DataSourcesPopover.jsx` | Durum göstergesi, talep uyarısı, veri kaynakları kutusu | Durum ve lisans görünsün | SCRUM-37 |
| `src/utils/networkLayers.js`, `networkLoadError.js`, `renderTiming.js` | Veri çevirme, hata metni, çizim süresi ölçümü | Ekrandan bağımsız test edilebilsin | SCRUM-33 |
| `src/styles/global.css` | Görünüm | Yeni kutular ve ekranlar | SCRUM-21, 33, 37 |
| `package.json` | Proje ayarı | `test` komutu eklendi | SCRUM-27 |

Silinenler: `public/network.geojson` (yerine `/api/network`, SCRUM-33) ve
`src/components/common/ApiStatusBadge.jsx` (yerine `SystemStatusBadge`, SCRUM-37).

### Belgeler ve ekip notları

| Dosya | Ne işe yarar | Neden değişti | Task |
|---|---|---|---|
| `docs/api/openapi.md` | API sözleşmesi | İki taraf aynı belgeye göre çalışsın | SCRUM-29 |
| `docs/data-layout.md` | Veri klasörü ve dosya biçimleri | Yeni dosyalar anlatıldı | SCRUM-24, 26, 28, 30, 34, 35 |
| `THIRD_PARTY_NOTICES.md` | Yazılım ve veri lisansları | OpenStreetMap, NYC Open Data, yeni kütüphaneler | SCRUM-25, 28, 30, 35 |
| `.claude/skills/auris-notes/` | Ekip kuralları ve karar günlüğü | Yeni: `analysis`, `core`, `demand`, `domain`, `map`, frontend `tests` notları | Çoğu görev |
| `.claude/skills/auris-task/`, `note/` | Ekip iş akışı tarifleri | Kapanış sırası, not boyutu kuralı | `4c07efa`, `2f6ed3e` |

Silinenler: `SCRUM-21.patch` (uygulandı), `docs/open-decisions-scrum-7.md` ve
`docs/scrum-6-7-action-plan.md` (kararlar auris-notes'a taşındı).

### Betikler (`scripts/`)

| Dosya | Ne işe yarar | Neden yazıldı | Task |
|---|---|---|---|
| `plot_volume_profile.py` | Saatlik hacim eğrisini resim olarak çizer | Profili gözle kontrol etmek | SCRUM-34 |
| `manual_sumo_run.sh` | Elle SUMO koşusu | Logu artık kendisi yazıyor | SCRUM-24 |

## 5. Testler

İki tür test var. **Unit** (birim) test tek bir parçayı kendi başına dener.
**Integration** (bütünleşme) test parçaları birlikte, gerekirse gerçek SUMO ile dener.

### Nasıl çalıştırılır

Docker dışında bir şey kurmak gerekmez. Komutlar depo kök klasöründe çalışır:

```sh
docker compose run --rm auris-tests                          # bütün backend testleri
docker compose run --rm auris-tests -v                       # aynısı, ayrıntılı
docker compose run --rm auris-tests -m "not integration"     # yalnızca unit
docker compose run --rm auris-tests -m integration           # yalnızca integration
docker compose run --rm auris-tests tests/unit/storage -v    # tek klasör
docker compose run --rm --entrypoint ruff auris-tests check --no-cache .   # kod biçimi
docker compose run --rm auris-frontend-tests                 # frontend testleri
```

`backend/requirements/` değişince önce `docker compose build auris-backend`
çalıştırın. Bu sprintte `pandas` ve `defusedxml` eklendiği için eski imajla testler
hata verir. Yalnızca kod veya test değiştiyse yeniden kurmak gerekmez.

### Sonuç (1 Ocak 2027, `4c07efa`)

| Paket | Sonuç |
|---|---|
| Backend, toplam 766 test | **765 geçti, 1 atlandı, 0 hata** |
| Backend unit (751) | 750 geçti, 1 atlandı |
| Backend integration (15) | 15 geçti |
| Frontend (57) | 57 geçti |
| `ruff` (kod biçimi) | Temiz |

- Backend paketi dört parçaya bölünüp aynı anda çalıştırıldı; parçaların toplamı, pytest'in bulduğu 766 testle aynıdır.
- Atlanan test `test_notices_name_the_nyc_traffic_counts_and_pandas`: lisans dosyası test konteynerine bağlı olmadığı için çalışmıyor.
- Bir uyarı var: FastAPI'nin test istemcisi `httpx` yerine `httpx2` öneriyor. Testleri etkilemiyor.

### Otomatik testler

Backend yolları `backend/tests/` klasörüne göredir.

| Test dosyası | Neyi doğrular | Kullandığı veri | Tür |
|---|---|---|---|
| `unit/domain/` (`test_base`, `test_network`, `test_demand`, `test_scenario`) | Modeller JSON'a yazılıp aynı okunuyor, hatalı alan reddediliyor | Kod içi örnekler | Unit |
| `unit/domain/test_intervention.py` | 6 müdahale tipi ve sınırları | `config/interventions.yaml` | Unit |
| `unit/domain/test_job.py`, `test_result.py` | İzin verilen durum geçişleri; eksik değer `null` | Kod içi örnekler | Unit |
| `unit/storage/test_scenario_store.py`, `test_job_store.py`, `test_layout.py` | Oluşturma, okuma, silme; kesintide eski dosyanın korunması | Geçici klasör | Unit |
| `unit/core/` (`test_config`, `test_logging`, `test_core_errors`) | Süre ayarı, logda iş kimliği, "bulunamadı" hatası | Ortam değişkenleri | Unit |
| `unit/sumo/test_cli.py`, `test_tools.py` | Yasak program, kabuk karakteri ve yasak yol reddi; zaman aşımı; ayar dosyaları | `fixtures/fake_sumo_tool.py` (sahte program) | Unit |
| `unit/test_no_shell_calls.py` | Kodda kabuk çağrısı yok | `backend/auris/` kaynak kodu | Unit |
| `unit/network/test_bootstrap.py` | Tekrar üretilebilir çıktı, `--force` koruması, manifest uyumu | Depodaki temel ağ | Unit |
| `unit/network/test_copy_manager.py` | Temel ağın değişmemesi, senaryoların ayrılığı | Geçici ağ dosyaları | Unit |
| `unit/network/test_geojson_exporter.py` | Yol ve kavşak katmanları, koordinatlar | Depodaki temel ağ | Unit |
| `unit/orchestration/test_system_status.py` | Ağ, talep ve kuyruk durumları | Geçici klasör, sahte kuyruk | Unit |
| `unit/api/routes/` (6 dosya) | Gerçek ve sahte uçların başarı ve hata yanıtları | `samples.py`, geçici klasör | Unit |
| `unit/api/schemas/` (5 dosya) | İstek ve yanıt biçimleri, hata kataloğu | Kod içi örnekler | Unit |
| `unit/api/` (`test_main`, `test_deps`, `test_error_handlers`, `test_samples`) | Açılış denetimi, hataların HTTP yanıtına çevrilmesi, örneklerin tutarlılığı | Depodaki temel ağ, örnekler | Unit |
| `unit/api/test_openapi_contract.py` | Uçların yolu, durum ve hata kodları | Testin içindeki tablo | Unit |
| `unit/cli/` (5 dosya) | Komutların parametreleri ve çıkış kodları | Geçici klasör | Unit |
| `unit/demand/test_cleaning.py`, `test_edge_matching.py`, `test_counts_output.py` | Temizleme kuralları, yola eşleme, çıktı biçimi | `fixtures/atvc_counts.sample.csv`, temel ağ | Unit |
| `unit/demand/test_demand_notices.py` | `pandas` sürümü, lisans metni (ikincisi atlanıyor) | Kurulu paketler | Unit |
| `unit/demand/test_volume_profile.py` | Saatlik hesap, tahmin işareti, aralık toplamı | Kod içi sayımlar | Unit |
| `unit/analysis/parsers/test_edgedata_parser.py` | Doğru değerler, kesik dosya ve zararlı XML reddi | `fixtures/edgedata-output*.xml` | Unit |
| `integration/test_bootstrap_pipeline.py` | Boş klasörden ağ kurulumu, iki kurulumun aynı olması | `fixtures/minimal_pilot.osm`, gerçek netconvert; indirme sahte | Integration |
| `integration/test_domain_files.py` | Modellerin dosyaya yazılıp okunması | Geçici klasör | Integration |
| `integration/test_network_api_and_copy.py` | API'nin dosyalarla, kopyanın SUMO okuyucusuyla uyumu | Temel ağ | Integration |
| `integration/test_scenario_job_stores.py` | Senaryo → ağ kopyası → iş → silme | Temel ağ | Integration |
| `integration/test_sumo_chain.py` | Gerçek SUMO koşusu, aynı girdide aynı sonuç, çıktının okunması | `fixtures/trips-10min.sample.xml` (10 dakikalık talep) | Integration |
| `integration/test_prepare_demand_pipeline.py`, `test_volume_profile_pipeline.py` | Ham sayımdan temiz dosyaya ve saatlik profile | `fixtures/atvc_counts.sample.csv` | Integration |

Frontend yolları `frontend/tests/` klasörüne göredir; hepsi sahte `fetch` ile, ağ
bağlantısı olmadan çalışır.

| Test dosyası | Neyi doğrular | Kullandığı veri | Tür |
|---|---|---|---|
| `api/` (`client`, `networkApi`, `scenarioApi`, `jobApi`, `resultApi`) | İstek biçimi, hata gerekçesinin korunması | `helpers/mockFetch.js` | Unit |
| `constants/errorCodes.test.js` | Hata kodlarının sözleşmeyle aynı olması | `docs/api/openapi.md` | Unit |
| `constants/timeWindows.test.js` | Saat aralıklarının geçerliliği | Sabitler | Unit |
| `utils/networkLayers.test.js`, `networkLoadError.test.js`, `renderTiming.test.js` | Harita verisinin çevrilmesi, hata metni, süre ölçümü | Kod içi örnekler | Unit |

### Kabul kontrolleri

"Test" yazanlar yukarıdaki koşuda yeniden geçti. "Elle" yazanlar devir notlarından
alındı, bu belge için tekrarlanmadı.

| Task | `Bitti sayılır` maddesi | Nasıl kontrol edildi | Sonuç |
|---|---|---|---|
| SCRUM-16 | En az 3 bilgisayarda 4 servis healthy | Kayıt yok | (doğrulanamadı) |
| SCRUM-16 | README'de kurulum adımları | README okundu | Karşılandı |
| SCRUM-21 | Yollar doğru konumda çiziliyor | Elle, tarayıcıda | Karşılandı |
| SCRUM-21 | Tıklanan yolun bilgileri görünüyor | Elle: East 55th Street | Karşılandı |
| SCRUM-24 | Zaman aşımı, hata kodu, kabuk karakteri, yol ve program reddi | Test: `test_cli.py` | Karşılandı |
| SCRUM-24 | Kodda kabuk çağrısı yok | Test: `test_no_shell_calls.py` | Karşılandı |
| SCRUM-24 | Sprint 1'deki SUMO komutları çalışıyor | Test: `test_sumo_chain.py` | 10 dakikalık taleple karşılandı; 2 saatlik koşu ve `randomTrips` kapsam dışı |
| SCRUM-25 | JSON gidiş-dönüş, geçersiz geçiş ve değer reddi | Test: `unit/domain/` | Karşılandı |
| SCRUM-25 | İsimler raporlarla aynı | Elle karşılaştırma | Bilinçli farklar var (`domain.md`) |
| SCRUM-25 | Sprintin ilk haftasında bitmesi | Takvim | Karşılanmadı, 9 Aralık'ta bitti |
| SCRUM-26 | Yaşam döngüsü, bilinmeyen kimlik, kesinti, geçersiz geçiş | Test: `unit/storage/` | Karşılandı |
| SCRUM-26 | SCRUM-29 uçları depoları kullanabilir | Elle, geçici betikle | Biçimler uyumlu; uçtan uca test yok |
| SCRUM-27 | Her fonksiyon tarayıcıdan doğru JSON alıyor | Elle, 10 fonksiyon | Karşılandı |
| SCRUM-27 | 400 yanıtının gerekçesi kaybolmuyor | Test ve elle | Karşılandı |
| SCRUM-28 | Tek komutla temiz CSV ve meta | Elle, gerçek veriyle; ayrıca test | Karşılandı |
| SCRUM-28 | Eşlemeler haritada kontrol edildi | Elle, 4 yer | Karşılandı |
| SCRUM-28 | Kişisel veri yok | Elle, sütunlar incelendi | Karşılandı |
| SCRUM-29 | Uçlar `/docs` ekranında, örnek dönüyor | Elle; ayrıca route testleri | Karşılandı |
| SCRUM-29 | Ekip onayı, Jira'da "donduruldu" notu | Jira yorumları okundu | **Not yok** |
| SCRUM-29 | SCRUM-27 ve SCRUM-37 bağlanabiliyor | Elle | Karşılandı |
| SCRUM-30 | Boş klasörden tek komutla ağ ve manifest | Test: `test_bootstrap_pipeline.py` | Karşılandı; testte indirme sahte |
| SCRUM-30 | `--force` olmadan dosyalara dokunmuyor; iki kurulum aynı | Aynı test dosyası | Karşılandı |
| SCRUM-31 | `/api/network` JSON dönüyor | Elle; ayrıca test | Karşılandı |
| SCRUM-31 | Ağ yokken çökmüyor, `missing` dönüyor | Test: `test_network_routes.py` | Karşılandı |
| SCRUM-31 | Süre ve boyut ölçüldü | Elle | 9,73 ms; 62.717 bayt |
| SCRUM-32 | Temel ağ aynı kalıyor, kopyalar ayrı | Test: `test_copy_manager.py` | Karşılandı |
| SCRUM-32 | İşçi `base_network/` içine yazamıyor | Elle: `Read-only file system` hatası | Karşılandı |
| SCRUM-33 | Harita backend'den geliyor | Elle | Karşılandı |
| SCRUM-33 | Backend kapalıyken arayüz çökmüyor | Elle | Karşılandı |
| SCRUM-33 | İlk çizim süresi ölçüldü (R14) | Elle | 522 ms, hedef 3000 ms |
| SCRUM-34 | JSON atomik üretiliyor, 07–09 özeti yazıldı | Test ve elle | Karşılandı |
| SCRUM-34 | Saatlik eğri grafikle kontrol edildi | Elle, 3 yol | Karşılandı; grafikler Jira'da |
| SCRUM-35 | Örnek çıktı hatasız okunuyor, süre ölçüldü | Elle; ayrıca test | Ortanca 104 ms |
| SCRUM-37 | Ağ dosyası kaldırılınca kurulum ekranı, geri konunca harita | Elle | Karşılandı; SCRUM-27 ve 33'ten önce denendi, tekrarı kayıtlı değil |
| SCRUM-37 | Atıf haritada görünüyor | Elle | Karşılandı |

### Henüz test edilmeyenler

- **Kodu olup testi olmayan modüller:** `backend/auris/simulation/celery_app.py` ve `tasks.py`.
- **React bileşenleri ve hook'lar:** Harita, yol seçimi, kurulum ekranı ve durum göstergesi yalnızca elle denendi.
- **Gerçek harita indirmesi:** Birleştirilmiş kurulum komutunun internetten indirerek çalıştırıldığına dair kayıt yok.
- **Sözleşme belgesi:** Backend testi `openapi.md` dosyasını okumaz, tablonun elle yazılmış kopyasına bakar. Yalnızca hata kodları belgeyle karşılaştırılır (frontend testi).
- **Sessizce atlanan kontroller:** Lisans dosyası ve `docker-compose.yml` test konteynerinde olmadığı için bunlara bakan kontroller çalışmaz. İşçinin salt-okunur bağlantısı bu yüzden yalnızca elle doğrulandı.
- **Depo betikleri:** `scripts/` altındakilerin otomatik testi yok.
- **Henüz yazılmamış, dosyası boş 33 backend modülü:** müdahale uygulayıcıları, ağ doğrulama, metrik, karşılaştırma ve uyarı hesabı, talep modeli, simülasyon koşucusu, senaryo/iş/simülasyon servisleri ve diğerleri.

## 6. Kararlar

Bu sprintte alınan ve yürürlükte olan kararlar. Kayıt sütunu, kuralın
`.claude/skills/auris-notes/notes/` altındaki dosyasını gösterir. Ayrıntılı kural
metinleri oradadır; Sprint 1 kararları da aynı dosyalarda durur.

| Karar | Neden | Task | Kayıt |
|---|---|---|---|
| JSON'da camelCase, Python'da snake_case; yazma `to_json_dict()` ile | Dosya, API ve arayüz aynı adları kullansın | SCRUM-25 | `backend/domain.md` |
| Saatler UTC; hız birimi km/h; SUMO kimlikleri metin | Birim ve saat karışıklığı olmasın | SCRUM-25 | `backend/domain.md` |
| İş durumu yalnızca `transition()` ile değişir; PENDING → FAILED yok | Bekleyen iş kaybolmaz, yeniden kuyruğa girer | SCRUM-25 | `backend/domain.md` |
| Yol kapatma = şerit sayısı 0 | Ayrı bir müdahale tipi gerekmez | SCRUM-25 | `backend/domain.md` |
| Eksik değer `null`, asla 0 | "Ölçülmedi" ile "sıfır" karışmasın | SCRUM-25, 29, 34, 35 | `domain.md`, `demand.md`, `analysis.md` |
| SUMO yalnızca `auris.sumo.tools` ile çalışır; 4 program | Güvenlik ve tek log yeri | SCRUM-24 | `backend/sumo.md` |
| Bir işin SUMO süresi toplam 180 saniye | Kullanıcı en çok 3 dakika beklesin | SCRUM-24 | `backend/sumo.md` |
| SUMO logları atomik yazma kuralının tek istisnası | Loglar program çalışırken okunabilsin | SCRUM-24 | `backend/storage.md` |
| Resmî ağ parmak izi `manifest.json` içinde; üzerine yazmak için `--force` | Ağ yanlışlıkla değişmesin | SCRUM-30 | `backend/network.md` |
| Senaryo kopyası her seferinde temel ağdan yeniden üretilir | Eski değişiklikler birikmesin | SCRUM-32 | `backend/network.md` |
| Eksik veri sunucuyu çökertmez, durum ucu bildirir | Kullanıcı sorunu ekranda görsün | SCRUM-31 | `frontend/api.md` |
| Sistem durumu yalnızca açılışta ve "Tekrar dene" ile okunur | Her sorgu ağ dosyasının parmak izini hesaplar | SCRUM-37 | `frontend/api.md` |
| Harita, temel ağ `ok` değilse açılmaz | Eksik veriyle yanıltıcı harita gösterilmesin | SCRUM-37 | `frontend/api.md` |
| Ağ haritaya yalnızca `GET /api/network`'ten gelir | İki farklı ağ kopyası oluşmasın | SCRUM-33 | `frontend/map.md` |
| Lisans atfı tek sabitten gelir (`MAP_ATTRIBUTION`) | Yeni veri kaynağı unutulmasın | SCRUM-37 | `frontend/map.md` |
| `openapi.md` API sözleşmesidir; değişiklik ekip onayı ister | İki taraf habersiz değişiklik yapmasın | SCRUM-29 | `frontend/api.md` |
| Arayüz `code` alanına göre karar verir | Metin değişince davranış bozulmasın | SCRUM-29, 27 | `frontend/api.md` |
| Her saat aralığının kendi temel koşusu var (HLD'den farklı) | Farklı saatler karşılaştırılamaz | SCRUM-29 | `backend/domain.md` |
| Gece aralığı 21:00–23:00 | Aralık gece yarısına değemez | SCRUM-27 | `frontend/api.md` |
| Frontend testleri `node:test` ile, Docker'da | Ek kütüphane ve kurulum gerekmesin | SCRUM-27 | `frontend/tests.md` |
| Aynı yoldaki sayım noktalarının ortalaması alınır | Aynı araçlar iki kez sayılmasın | SCRUM-34 | `backend/demand.md` |
| Tahmini değerler silinmez, işaretlenir | Zayıf veri gizlenmesin | SCRUM-34 | `backend/demand.md` |
| Kod değişince backend imajı yeniden kurulmalı | İmaj, kodun kopyasını taşır | SCRUM-34 | `compose.md` |
| SUMO XML'i yalnızca `defusedxml` ile okunur; bozuk çıktı işi FAILED yapar | Güvenlik; yarım sonuç gösterilmesin | SCRUM-35 | `backend/analysis.md` |
| Aktif senaryo sunucu belleğinde | Yeniden başlatınca temel harita gösterilsin | SCRUM-26 | **auris-notes'ta yok**; `docs/data-layout.md` |
| `job.json`'u backend oluşturur, sonra işçi yazar | İş kuyruğa girmeden kaydı olsun | SCRUM-26 | **auris-notes'ta yok**; `docs/data-layout.md` |
| Sayım temizleme kuralları (önce yön, 1 saatlik sıfır dizisi, kapasite sınırı) | Ters yöne eşleme ve cihaz arızası ayıklansın | SCRUM-28 | **auris-notes'ta yok**; devir notu |

## 7. Sözlük

Bu sprintte öne çıkan terimler; açıklamaları [ortak sözlükte](../glossary.md):

[aktif senaryo](../glossary.md#aktif-senaryo) ·
[alan modeli](../glossary.md#alan-modeli) ·
[API sözleşmesi](../glossary.md#api-sözleşmesi) ·
[atomik yazma](../glossary.md#atomik-yazma) ·
[ATVC](../glossary.md#atvc) ·
[baseline](../glossary.md#baseline) ·
[bootstrap](../glossary.md#bootstrap) ·
[çalışma kopyası](../glossary.md#çalışma-kopyası) ·
[denetim kopyası](../glossary.md#denetim-kopyası) ·
[depo (store)](../glossary.md#depo-store) ·
[devre kesici](../glossary.md#devre-kesici) ·
[doğrulama kapısı](../glossary.md#doğrulama-kapısı) ·
[duarouter](../glossary.md#duarouter) ·
[edgedata](../glossary.md#edgedata) ·
[estimated](../glossary.md#estimated) ·
[GeoJSON](../glossary.md#geojson) ·
[hacim profili](../glossary.md#hacim-profili) ·
[hata kataloğu](../glossary.md#hata-kataloğu) ·
[iç edge](../glossary.md#iç-edge) ·
[kilitli edge](../glossary.md#kilitli-edge) ·
[manifest](../glossary.md#manifest) ·
[müdahale](../glossary.md#müdahale) ·
[od2trips](../glossary.md#od2trips) ·
[ODbL](../glossary.md#odbl) ·
[pane](../glossary.md#pane) ·
[SHA-256](../glossary.md#sha-256) ·
[soğuk başlangıç](../glossary.md#soğuk-başlangıç) ·
[stub](../glossary.md#stub) ·
[uç](../glossary.md#uç) ·
[yol hapsi](../glossary.md#yol-hapsi) ·
[zero_run](../glossary.md#zero_run)

## 8. Açık konular ve riskler

### Ekibin karar vermesi gerekenler

1. **Sözleşme onayı:** `openapi.md` "agreed" diyor, ama Jira'da beklenen "donduruldu" yorumu yok. Onay verildiyse SCRUM-29'a yazılmalı.
2. **Müdahale sınırlarını daraltmak:** `interventions.yaml` sınırları daraltılırsa eski senaryo ve iş dosyaları açılamaz. Devir notunun önerisi sınırları yalnızca genişletmek. Karar çıkana kadar daraltmayın.
3. **Tahmini saatler doğrulamada kullanılsın mı?** Bugün varsayılan olarak kullanılıyor (SCRUM-34).
4. **SCRUM-16'nın kanıtı:** Hangi bilgisayarlarda ve işletim sistemlerinde denendiği yazılmalı.
5. **13 görevin incelemesi:** Kimin inceleyeceği ve neyin beklendiği Jira'da yazmıyor.

### Bilinen eksikler

- **Kurulum komutu Docker'da çalışmaz:** "Kurulum gerekli" ekranı ağ eksikken `bootstrap_network` komutunu öneriyor. Bu komut OSMnx ister ve OSMnx Docker imajlarında yok; README ise Python kurmaya gerek olmadığını söylüyor. Ağ dosyaları Git'te olduğu için normal kurulumda sorun çıkmaz.
- **Kaydedilmemiş kararlar:** SCRUM-26 ve SCRUM-28 kararları auris-notes'ta yok; `/note` ile eklenmeli.
- **Çelişen kural:** `network.md`, `buffer_m` değerinin yalnızca harita indirmede kullanıldığını söylüyor; sayım temizleme de kullanıyor.
- **İki farklı hata adı:** Kod yorumunda ve testlerde `SUMO_TIMEOUT`, sözleşmede `SIMULATION_TIMEOUT` geçiyor. İşçi sözleşmedekini kullanmalı.
- **Ekrandaki örnek sayılar:** Ana ekrandaki "Toplam Araç", "Ort. Hız" ve "Ağ Uzunluğu" kartları sabit yer tutucudur, gerçek sonuç değildir.
- **Boş belgeler:** `docs/adr/` altındaki dosyalar ve `docs/traceability.md` boş; HLD ve diğer raporlar `docs/reports/` içinde yok.

### Riskler

- **Tek bozuk kayıt listeyi düşürebilir:** Depoların `list_all()` fonksiyonu bozuk bir `scenario.json` veya `job.json` dosyasında hata verir (kod okumasından, denenmedi).
- **Eş zamanlı değişiklik:** Depolarda kilit yok; aynı anda gelen iki müdahale isteğinden biri kaybolabilir.
- **Yarım kalan işler:** İşçi çökerse iş RUNNING olarak kalır. Bunu ve bekleyen işlerin yeniden kuyruğa alınmasını üstlenen bir görev yok (SCRUM-25 ve 26 devir notları).
- **Az ve eski sayım verisi:** 101 yolun 85'inde sayım yok. Verinin çoğu 2009–2019'dan; doğrulamada ölçekleme gerekebilir.
- **Birleştirilmemiş dal:** Sprint 2'nin işleri yalnızca `sprint-2` dalında; `dev` ve `main` geride.

### Sprint 3 neye dayanıyor

Jira'da Sprint 3 (`S3 - Uçtan Uca v0`) 4–17 Ocak 2027 için planlı.

| Sprint 3 işi | Sprint 2'den kullanacağı parça | Dikkat |
|---|---|---|
| İşçinin gerçek SUMO koşusu | `sumo/tools.py`, `job_store.py` | Talep dosyaları henüz üretilmiyor; iki SUMO ayar dosyası boş |
| `POST /api/simulate` gerçek olacak | API sözleşmesi, depolar, kuyruk | `NotFoundError` → 404 çevrimi eksik |
| İlk 2 müdahale ve doğrulama kapısı | `copy_manager.py`, `domain/intervention.py` | Kopya bugün dolu müdahale listesini reddediyor |
| Metrikler ve ısı haritası verisi | `edgedata_parser.py`, `MetricResult` | Kilitli yollar ortalamadan düşürülmemeli |
| Arayüzde iş takibi, müdahale paneli, hata penceresi | `jobApi.js`, `scenarioApi.js`, `errorCodes.js` | Ekran bileşenlerinin dosyaları boş |
| SCRUM-36: yol/kavşak seçimi ve bilgi paneli | `NetworkMap.jsx`, `JunctionLayer.jsx` | Trafik ışığı işaretleri OpenStreetMap kimliği taşıyor, SUMO kimliği değil |
