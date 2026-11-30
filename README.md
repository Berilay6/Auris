# AURIS

Akıllı Trafik Akış Simülasyonu ve Yol Tasarım Karar Destek Sistemi.

## Kurulum

Gerekli tek araç Docker'dır (Windows ve macOS için Docker Desktop, Linux için
Docker Engine + Compose eklentisi). Python, SUMO veya Node kurmanız gerekmez.

Sistemi tek komutla başlatın:

```sh
# Linux, macOS veya Windows'ta Git Bash
sh scripts/bootstrap.sh
```

```powershell
# Windows PowerShell
powershell -ExecutionPolicy Bypass -File scripts\bootstrap.ps1
```

Betik iki şey yapar:

1. `.env` dosyası yoksa `.env.example` dosyasından oluşturur. Var olan `.env`
   dosyasına dokunmaz.
2. İmajları kurar ve 4 servisi başlatır. Tüm servisler `healthy` olunca biter.
   İlk kurulum birkaç dakika sürebilir.

Kontrol:

| Ne | Komut / adres | Beklenen |
|---|---|---|
| Servisler | `docker compose ps` | 4 servis de `healthy` |
| Arayüz | http://localhost:8080 | Harita sayfası açılır |
| Backend | http://localhost:8080/api/health | `{"status":"ok"}` |

Servisler şu sırayla açılır: `auris-broker` → `auris-backend` →
`auris-worker` → `auris-frontend` (HLD §3.7.1).

Durdurmak için: `docker compose down`

Linux'ta kullanıcı kimliğiniz 1000 değilse, `.env` içindeki `AURIS_UID` ve
`AURIS_GID` değerlerini `id -u` ve `id -g` çıktısıyla değiştirin. Aksi hâlde
servisler `auris-data/` klasörüne yazamayabilir.

Testler için: [backend/README.md](backend/README.md)
