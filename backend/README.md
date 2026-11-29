# Auris Backend

## Testler nasıl çalışır

Testler Docker'da, `auris-tests` servisiyle çalışır. Bilgisayara Python ya da SUMO kurmak gerekmez. Komutlar repo kök klasöründen çalıştırılır:

```bash
docker compose build auris-backend                       # ilk sefer ve requirements/ değişince
docker compose run --rm auris-tests                      # bütün testler
docker compose run --rm auris-tests -m "not integration" # sadece unit testler
docker compose run --rm auris-tests -m integration       # SUMO gerektiren integration testler
docker compose run --rm auris-tests tests/unit/storage -v  # tek klasör, ayrıntılı
docker compose run --rm --entrypoint ruff auris-tests check --no-cache .  # kod biçimi
```

- `auris-tests` servisi `auris/backend` imajını kullanır ve `backend/` klasörünü konteynere bağlar. Testler imaja kopyalanmaz, bu yüzden bir testi değiştirdikten sonra imajı yeniden kurmak gerekmez.
- Testler geçici bir `auris-data` klasörü kullanır (`tests/conftest.py`), gerçek veri klasörüne yazmaz. Temel ağ (`auris-data/base_network/`) konteynere salt-okunur bağlanır.
- Konteynerin internet erişimi yoktur.
- Unit testler `tests/unit/<modül>/` altında, kod ağacıyla aynı düzende durur. Birden fazla parçayı birleştiren ya da SUMO çalıştıran testler `tests/integration/` altındadır ve `@pytest.mark.integration` ile işaretlenir. Küçük örnek dosyalar `tests/fixtures/` altında durur.
- Ayarlar `pyproject.toml` içindeki `[tool.pytest.ini_options]` ve `[tool.ruff]` bölümlerinden okunur.
