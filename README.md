# Enefit Prosumer Analytics

Dashboard interaktif dan laporan temuan bisnis yang memetakan perilaku pelanggan panel surya (**Prosumer**) di Estonia, pembentukan **Duck Curve**, sensitivitas cuaca & **Weather Forecast Error** D-1, serta simulasi **Estimated Imbalance Exposure** berbasis **Day-Ahead Price** (`1 Sep 2021 – 29 Mei 2023`, `636` hari bersih).

> **Tautan Dashboard Live (Streamlit Community Cloud):**
> [`https://enefit-prosumer-analytics.streamlit.app`](https://enefit-prosumer-analytics.streamlit.app) *(Placeholder — tautan demo live diperbarui setelah deploy ke Streamlit Community Cloud)*.
>
> *Catatan akses:* Aplikasi berjalan di paket gratis Streamlit Community Cloud. Jika tautan lama tidak dibuka, cukup klik tombol **Wake up** dan tunggu sekitar **15–30 detik** hingga server kembali aktif.

---

## Ringkasan Eksekutif (30 Detik)

Pertumbuhan panel surya **Prosumer** di Estonia menggeser beban bersih jaringan (**Net Load**) menjadi lebih rendah pada tengah hari saat **Production** memuncak pukul `12:00`, sebelum melonjak tajam setiap sore menjelang malam (**Evening Ramp**). Ketika perubahan cuaca dan melesetnya ramalan cuaca satu hari sebelumnya (**Weather Forecast Error** D-1) membuat **Net Load** aktual melenceng dari pola hari sebelumnya (`t − 24 jam`), pengelola portofolio seperti Enefit menghadapi risiko finansial akibat **Shortage** maupun **Surplus**—terutama saat **Day-Ahead Price** bergejolak hingga `4.000,00 EUR/MWh` pada krisis energi Agustus 2022 ataupun turun di bawah nol pada **28 Negative Price Hour**.

| KPI Utama (Skala Nasional, Pengali Dasar `1,0x`) | Nilai Terverifikasi | Konteks Utama |
|---|---:|---|
| **Evening Ramp** Rata-rata | **24,95 MWh/hari** | `Max Hourly Ramp`: `25,51 MWh/jam` (puncak sore pukul `20:00`) |
| **Solar Export Ratio** | **6,07%** | Rasio **Production** terhadap **Installed Capacity** (`Residential` `7,73%` vs `Business` `4,94%`) |
| **Estimated Imbalance Exposure** | **€19,00 jt** (`€18.995.811,50`) | **Shortage** `54,75%` (`€10,40 jt`) vs **Surplus** `45,25%` (`€8,59 jt`); rentang `0,5x–2,0x`: `€9,50 jt – €37,99 jt` |
| Median **Day-Ahead Price** | **128,41 EUR/MWh** | Puncak krisis `4.000,00 EUR/MWh`; **28 Negative Price Hour** (terendah `-10,06 EUR/MWh`) |

![Pratinjau Tab 1 Ringkasan Dashboard Enefit Prosumer Analytics](assets/01-ringkasan.png)

---

## Konteks Masalah & 4 Pertanyaan Bisnis

Sebagai perusahaan energi dan penyedia layanan kelistrikan di Estonia, **Enefit** perlu menyeimbangkan pasokan pasar (*day-ahead*) dengan perilaku **Prosumer**—pelanggan rumah tangga (*Residential*) maupun bisnis (*Business*) yang memiliki panel surya sehingga bisa membeli listrik (**Consumption**) sekaligus mengirim kelebihan listrik ke jaringan (**Production**).

Analisis ini disusun untuk menjawab **4 pertanyaan bisnis utama** secara runtut dari pola operasional hingga mitigasi risiko kontrak:

1. **Pola Duck Curve:** Kapan dan pada **Customer Segment** mana (*Residential* vs *Business*, serta antar 4 musim Estonia) selisih **Production** dan **Consumption** membentuk "perut" siang dan **Evening Ramp** paling curam di jaringan?
2. **Pengaruh Cuaca ke Panel Surya:** Faktor cuaca apa (*Solar Radiation*, *Cloud Cover*, *Temperature*, *Snowfall / Rain*) yang paling memengaruhi **Solar Export Ratio**, dan seberapa besar **Weather Forecast Error** D-1 memicu lonjakan **Simulated Imbalance**?
3. **Simulasi Dampak Biaya Imbalance per Wilayah:** **County** mana yang menyumbang **Estimated Imbalance Exposure** terbesar saat dihitung dengan **Day-Ahead Price**?
4. **Dampak Kontrak & Risiko Harga Ekstrem:** Bagaimana perbandingan profil risiko antar **Contract Type** (*Spot*, *Fixed*, *Combined*, *General service*), khususnya saat krisis Agustus 2022 dan kejadian **Negative Price Hour**?

---

## Temuan Utama per Topik

### 4.1 Pola Duck Curve & Evening Ramp (Tab 2)

![Tab 2 Duck Curve dan Perbandingan Customer Segment](assets/02-duck-curve.png)

- **Temuan & angka kunci:** Secara nasional, **Production** memuncak pukul `12:00` (`18,57 MWh`), menekan **Net Load** ke titik terendah pukul `12:00` (`11,36 MWh`) sebelum menanjak menuju puncak sore pukul `20:00` (`32,00 MWh`) dengan **Evening Ramp** rata-rata `24,95 MWh/hari` dan **Max Hourly Ramp** `25,51 MWh/jam`. Dari sisi musiman, *Spring* (`48,14 MWh/hari`; `Solar Export Ratio` `10,53%`) dan *Summer* (`42,37 MWh/hari`; `12,50%`) membentuk kurva paling curam dibandingkan *Autumn* (`15,48 MWh/hari`) maupun *Winter* (`2,16 MWh/hari`; `0,50%`). Di tingkat **Customer Segment**, *Residential* menyumbang `51,56%` total **Production** (`45.653,27 MWh`; **Solar Export Ratio** `7,73%`) meski hanya `13,24%` total **Consumption**, sehingga **Net Load** rata-ratanya menjadi negatif pada pukul `09:00–16:00` (terendah `-7,08 MWh` pukul `13:00`). Sebaliknya, *Business* menyerap sebagian besar energi di jam kerja (**Solar Export Ratio** `4,94%`, menyumbang `86,76%` **Consumption**) sehingga **Net Load** tetap positif sepanjang hari (`18,38–29,25 MWh`).
- **Arti bagi bisnis:** Tanjakan **Evening Ramp** sebesar `>42–48 MWh/hari` pada *Spring* dan *Summer* memaksa perencanaan pengadaan pasokan sore (`17:00–22:00`) yang jauh lebih agresif, sementara aliran balik **Production** *Residential* di siang hari menciptakan kelebihan pasokan lokal pada pukul `09:00–16:00`.
- **Saran aksi:** Fokuskan program pergeseran beban (*load shifting* pemanas air, pengisian EV, atau baterai lokal) pada kelompok **Prosumer** *Residential* agar sebagian **Production** siang dipakai sendiri alih-alih meluap ke jaringan pukul `11:00–14:00`.

### 4.2 Pengaruh Cuaca & Weather Forecast Error D-1 (Tab 3)

![Tab 3 Pengaruh Cuaca dan Weather Forecast Error D-1](assets/03-cuaca.png)

- **Temuan & angka kunci:** Pada jam siang (`06:00–20:00`, `143.100` observasi jam-county di `15` **County** daratan), **Solar Export Ratio** berkorelasi sangat kuat dengan radiasi matahari (`r = +0,89`), melonjak dari `0,10%` (`0–10 W/m²`) hingga `41,64%` (`>500 W/m²`). Sebaliknya, tutupan awan berkorelasi negatif (`r = -0,43`: langit cerah `0–20%` menghasilkan `18,88%` vs mendung tebal `80–100%` hanya `3,22%`), salju menekan ekspor ke `0,96%` (vs `11,19%` saat kering), dan suhu hangat (`>20 °C`) mencapai `26,19%` seiring puncak musim cerah. Untuk akurasi ramalan D-1, rata-rata deviasi absolut (**MAE**) mencapai `17,87` poin persen untuk tutupan awan dan `31,62 W/m²` untuk radiasi surya; ketika `|Weather Forecast Error|` radiasi surya melebihi `80 W/m²`, rata-rata `|Simulated Imbalance|` per **County** melonjak **`2,24×`** dari `0,49 MWh/jam` (`0–15 W/m²`) menjadi `1,11 MWh/jam` (**Shortage** `0,59 MWh/jam` vs **Surplus** `0,51 MWh/jam`).
- **Arti bagi bisnis:** Ketidaktepatan ramalan cuaca D-1 bukan sekadar gangguan metrik meteorologi—ketika radiasi surya meleset `>80 W/m²`, volatilitas **Net Load** portofolio meningkat lebih dari dua kali lipat dan langsung memperlebar risiko **Shortage** maupun **Surplus** di pasar *day-ahead*.
- **Saran aksi:** Integrasikan penyesuaian prakiraan radiasi surya jangka pendek (*intraday* / beberapa jam sebelum pengiriman) terutama pada bulan transisi berawan cepat (*Spring* & *Autumn*) sebelum posisi keseimbangan ditutup.

### 4.3 Simulasi Estimated Imbalance Exposure per County & Segmen (Tab 4 — Kiri)

![Tab 4 Peringkat Exposure per County dan Risiko Contract Type](assets/04-biaya-kontrak.png)

- **Temuan & angka kunci:** Total **Estimated Imbalance Exposure** nasional pada pengali `1,0x` mencapai `€18.995.811,50` (`€19,00 jt`), dengan porsi **Shortage** sedikit lebih besar (`54,75%` / `€10,40 jt`) dibandingkan **Surplus** (`45,25%` / `€8,59 jt`). Pada skala sensitivitas `0,5x–2,0x`, nilainya bergerak linear antara `€9,50 jt` hingga `€37,99 jt`. Dari `15` **County** daratan, dua wilayah utama saja—**Harjumaa** (`€5,52 jt`; `29,07%` nasional / `29,46%` daratan) dan **Tartumaa** (`€3,37 jt`; `17,74%` nasional / `17,99%` daratan)—menyumbang **`46,81%` eksposur nasional** (`47,45%` daratan), disusul **Pärnumaa** (`€1,60 jt`; `8,42%` nasional). Dari sisi **Customer Segment**, kelompok *Business* mendominasi **`77,31%`** total eksposur (`€14,69 jt`) dibandingkan *Residential* (`22,69%` / `€4,31 jt`). Catatan: **County** berkode `UNKNOWN` hanya menyumbang `1,35%` eksposur nasional (`€257,1 rb`).
- **Arti bagi bisnis:** Risiko ketidakseimbangan sangat terkonsentrasi secara geografis dan segmen: mengoptimalkan peramalan hanya pada `2–3` **County** terbesar dan portofolio *Business* sudah menyentuh lebih dari separuh total eksposur simulasi nasional.
- **Saran aksi:** Prioritaskan pemantauan telemetri serta kalibrasi model prakiraan beban/ekspor **Prosumer** di **Harjumaa**, **Tartumaa**, dan **Pärnumaa**—khususnya pada klaster **EIC Count** *Business* berkapasitas besar.

### 4.4 Risiko Contract Type, Krisis 2022 & 28 Negative Price Hour (Tab 1 & Tab 4 — Kanan)

- **Temuan & angka kunci:** Dilihat dari **Contract Type** (panel kanan Tab 4 dan grafik harga Tab 1), **Spot** menanggung **`75,65%`** dari seluruh **Estimated Imbalance Exposure** (`€14,37 jt`), disusul **Fixed** (`14,68%` / `€2,79 jt`), **Combined** khusus *Business* (`9,09%` / `€1,73 jt`), dan **General service** (`0,59%` / `€111,1 rb`). Kombinasi *Business* + *Spot* sendiri menyumbang **`58,23%`** eksposur nasional (`€11,06 jt`), sedangkan *Residential* + *Spot* `17,42%` (`€3,31 jt`). Guncangan harga terlihat pada dua ekstrem berbeda: saat krisis gas Agustus 2022 (**Day-Ahead Price** mencapai puncak `4.000,00 EUR/MWh` pada `17 Agu 2022 pukul 17:00`, dengan median bulanan `361,92 EUR/MWh`), satu bulan saja menyumbang `€2,89 jt` (`15,20%` eksposur `21` bulan, dengan `73,32%` di antaranya pada **Spot**). Sebaliknya, pada akhir periode muncul **`28` Negative Price Hour** (`24` jam pada Mei 2023, `2` jam April 2023, `2` jam Desember 2022; terendah `-10,06 EUR/MWh`), di mana `26` dari `28` jam terjadi pada jam siang (`06:00–20:00`) dan `77,68%` eksposur jam minus (`€1.007,02` dari `€1.296,42`) terkonsentrasi pada **Contract Type** *Spot*.
- **Arti bagi bisnis:** Meskipun nilai nominal eksposur pada `28` **Negative Price Hour** masih kecil dibandingkan krisis 2022, kemunculan `24` jam negatif hanya dalam bulan Mei 2023 menandai pergeseran risiko struktural baru: **Prosumer** dengan tarif **Spot** mulai terpapar penalti pasar saat **Production** surya membanjiri jam siang.
- **Saran aksi:** Tinjau ulang desain produk **Contract Type** untuk portofolio *Business* + *Spot* dengan opsi mekanisme *curtailment* pintar atau insentif konsumsi siang hari saat **Day-Ahead Price** mendekati nol/negatif, serta edukasi lindung nilai (*hedging*) menjelang periode puncak harga.

---

## Tabel Ringkasan Rekomendasi Prioritas

| Saran Aksi | Target (`County` / `Customer Segment` / `Contract Type`) | Bukti Data | Dampak Bisnis yang Diharapkan |
|---|---|---|---|
| **Prioritaskan kalibrasi model prakiraan beban & ekspor** | **Harjumaa**, **Tartumaa**, **Pärnumaa** · *Business* + *Spot* | Top 2 **County** menyumbang `46,81%` eksposur nasional (`€8,89 jt` pada `1,0x`; Top 3 = `55,23%`), sementara *Business* + *Spot* mencapai `58,23%` (`€11,06 jt`; rentang simulasi nasional `0,5x–2,0x` = `€9,50 jt – €37,99 jt`). | Menekan porsi deviasi **Shortage** (`54,75%`) dan **Surplus** (`45,25%`) pada pusat beban bernilai eksposur tertinggi tanpa perlu investasi merata di wilayah kecil. |
| **Tambahkan penyesuaian cuaca *intraday* berbasis radiasi surya** | Seluruh `15` **County** daratan (terutama musim *Spring* & *Summer*) | `MAE` radiasi surya D-1 `31,62 W/m²`; saat `|Weather Forecast Error| > 80 W/m²`, rata-rata `|Simulated Imbalance|` naik `2,24×` (`0,49` → `1,11 MWh/jam`), sementara *Spring* & *Summer* mencatat **Evening Ramp** `48,14` & `42,37 MWh/hari`. | Memperkecil selisih prediksi ekspor surya siang hari dan mempersiapkan transisi pasokan sore (`17:00–22:00`) lebih dini. |
| **Dorong *load shifting* & konsumsi mandiri jam siang** | *Residential* (dan *Business* ber-**Contract Type** *Spot*) | *Residential* mencatat **Solar Export Ratio** `7,73%` dan **Net Load** negatif terus pukul `09:00–16:00` (`-7,08 MWh` pukul `13:00`), sementara `24` dari `28` **Negative Price Hour** muncul pada siang Mei 2023 (`26/28` di `06:00–20:00`). | Mengurangi ekspor surya saat **Day-Ahead Price** negatif dan meratakan perut **Duck Curve** sebelum lonjakan sore pukul `20:00`. |
| **Evaluasi skema kontrak & *smart curtailment* untuk tarif fleksibel** | **Contract Type** *Spot* (`75,65%`) & *Business* | **Spot** menanggung `75,65%` eksposur total (`€14,37 jt`), `€2,12 jt` saat krisis Agu 2022 (`4.000,00 EUR/MWh`), dan `€1.007,02` (`77,68%`) pada `28` **Negative Price Hour**. | Melindungi margin portofolio dan **Prosumer** dari dua risiko ekstrem sekaligus: lonjakan harga krisis maupun penurunan **Day-Ahead Price** di bawah nol. |

---

## Ringkasan Data, Asumsi & Batasan + Panduan Lokal & Referensi

### Batasan Data & Catatan Transparansi

- **Cakupan jendela bersih (`636` hari):** Data diselaraskan pada rentang **`1 Sep 2021 – 29 Mei 2023`** (`15.264` jam agregat) agar seluruh tabel energi, **Installed Capacity**, harga listrik, harga gas, dan cuaca memiliki cakupan 24 jam penuh (`100%` kecocokan `client.csv`). Pemotongan 2 hari terakhir (`30–31 Mei 2023`) mengecualikan `1` jam negatif (`2023-05-30 23:00`, `-1,29 EUR/MWh`), sehingga jendela bersih memuat **`28` Negative Price Hour** (dari `29` jam pada dataset mentah).
- **Nilai kosong transisi DST tanpa imputasi:** Sebanyak **`528` baris `target` kosong** (`264` pasangan unit-jam pada pukul `03:00` di 4 tanggal transisi *Daylight Saving Time* Estonia) serta **`2` jam harga kosong** saat transisi DST musim semi (`2022-03-27 02:00` dan `2023-03-26 02:00`) dibiarkan `NaN` tanpa pengisian buatan.
- **Perlakuan County `UNKNOWN`:** **County** berkode `12` (`UNKNOWN`, `1` unit *Business* + *Spot*, `1,35%` eksposur nasional, `0,11%` **Production**, `1,80%` **Consumption**) tetap masuk ke total nasional dan **Duck Curve**, namun tidak memiliki koordinat stasiun cuaca sehingga dikecualikan dari analisis cuaca (Tab 3) dan peringkat `15` **County** daratan (Tab 4).
- **Sifat simulasi biaya:** Dataset kompetisi tidak menyertakan biaya penalti keseimbangan aktual dari operator jaringan (TSO) maupun Enefit. **Simulated Imbalance** dihitung dengan baseline `Net Load[t] − Net Load[t − 24 jam]` per `prediction_unit_id`, dan **Estimated Imbalance Exposure** memakai rumus linear `|Simulated Imbalance| × |Day-Ahead Price| × pengali` (`0,5x–2,0x`, default `1,0x`). Di sistem nyata, **Surplus** satu segmen dapat sebagian mengimbangi **Shortage** segmen lain di tingkat agregasi portofolio.
- **Atribusi Sumber Data:** Dataset publik berasal dari kompetisi Kaggle [*Enefit - Predict Energy Behavior of Prosumers*](https://www.kaggle.com/competitions/predict-energy-behavior-of-prosumers) (~`1,01 GB` data mentah di `data/raw/`, tidak ikut disimpan di Git).

### Kamus Istilah & Lisensi

- Seluruh istilah domain (`Prosumer`, `Net Load`, `Duck Curve`, `Evening Ramp`, `Solar Export Ratio`, `Weather Forecast Error`, `Day-Ahead Price`, `Negative Price Hour`, `Simulated Imbalance`, `Estimated Imbalance Exposure`, dll.) mengikuti definisi baku pada **[`GLOSSARY.md`](GLOSSARY.md)**.
- Proyek ini dirilis di bawah **[`LICENSE`](LICENSE)** (MIT License).

### Menjalankan Dashboard & Pengujian Secara Lokal

Prasyarat: Python **`3.12`** (atau [`uv`](https://docs.astral.sh/uv/)). Tabel olahan (`data/processed/*.parquet`) sudah tersedia di repositori sehingga dashboard langsung berjalan tanpa perlu mengunduh data mentah Kaggle.

```bash
# 1. Buat virtual environment Python 3.12 & pasang dependensi
uv venv --python 3.12
uv pip install -r requirements.txt

# 2. Jalankan dashboard Streamlit secara lokal
uv run streamlit run app.py

# 3. Jalankan seluruh rangkaian pengujian otomatis (33 test)
uv run --with pytest pytest -v
```

<details>
<summary><strong>Detail Teknis: Aturan Pipeline Data, Skema 5 Tabel Parquet, Rumus Metrik & Struktur Repositori</strong></summary>

#### 1. Aturan Pembersihan & Pemrosesan (`src/build_processed_data.py`)
- **Penyelarasan Koordinat Stasiun Cuaca:** `weather_station_to_county_mapping.csv` memuat `112` titik grid; koordinat `(latitude, longitude)` dibulatkan 1 desimal (`ROUND(..., 1)`) untuk mengatasi perbedaan presisi *floating-point*, sehingga seluruh `49` stasiun daratan cocok `100%` ke `15` **County** daratan dan `63` titik laut dibuang.
- **Prakiraan Cuaca D-1 (`forecast_weather.csv`):** Dipilih khusus jendela `DATE(forecast_datetime) − DATE(origin_datetime) = 1 hari`; `98` duplikat transisi DST pada stasiun daratan dirata-ratakan, `cloudcover_total` dikalikan `100` agar selaras pada skala `0–100%`, dan sisa numerik negatif kecil pada radiasi surya dipotong ke `0`.
- **Single Source of Truth:** Seluruh angka ringkasan diverifikasi dan diekspor otomatis melalui `src/report_summary.py` ke `data/processed/pipeline_summary.json`.

#### 2. Skema 5 Tabel Olahan (`data/processed/`, total `19,49 MB` / `18,59 MiB`)
| File Parquet | Ukuran | Baris | Tingkat Rincian (*Grain*) & Kegunaan |
|---|---:|---:|---|
| `daily_unit_summary.parquet` | `1,97 MiB` | `41.919` | `(date, prediction_unit_id)` — KPI nasional, filter multi-dimensi, & peringkat `15` **County** |
| `monthly_hourly_profile.parquet` | `1,47 MiB` | `33.384` | `(year_month, county_id, customer_segment, contract_type, hour)` — Profil **Duck Curve** 24 jam |
| `hourly_county_weather.parquet` | `9,61 MiB` | `228.960` | `(datetime, county_id)` khusus `15` **County** daratan — Faktor cuaca & **Weather Forecast Error** siang (`06:00–20:00`) |
| `hourly_market_context.parquet` | `0,86 MiB` | `15.264` | `(datetime)` nasional — Tren **Day-Ahead Price**, harga gas acuan, puncak `4.000 EUR/MWh`, & `28` **Negative Price Hour** |
| `hourly_contract_segment.parquet` | `4,68 MiB` | `106.848` | `(datetime, customer_segment, contract_type)` — `7` kombinasi segmen/kontrak, **Evening Ramp**, & **Negative Price Hour** |

#### 3. Rumus Metrik Inti (`src/metrics.py`)
- `Net Load (MWh) = Consumption (MWh) − Production (MWh)`
- `Solar Export Ratio (%) = (Production (kWh) / Installed Capacity (kW)) × 100%` (secara agregat ditimbang oleh `capacity_kw_hours`)
- `Evening Ramp (MWh/hari) = max(Net Load pukul 17:00–22:00) − min(Net Load pukul 10:00–15:00)` pada hari yang sama
- `Simulated Imbalance (MWh) = Net Load[t] − Net Load[t − 24 jam]` (pencocokan timestamp eksak per `prediction_unit_id`; `> 0` = **Shortage**, `< 0` = **Surplus**)
- `Estimated Imbalance Exposure (EUR) = |Simulated Imbalance (MWh)| × |Day-Ahead Price (EUR/MWh)| × pengali`
- `Weather Forecast Error = Forecast (D-1) − Actual` pada jam siang `06:00–20:00`

#### 4. Struktur Repositori
```text
├── app.py                          # Aplikasi Streamlit 4 tab + sidebar filter
├── GLOSSARY.md                     # Kamus 19 istilah domain baku
├── LICENSE                         # Lisensi MIT
├── requirements.txt                # Dependensi ringan (streamlit, pandas, pyarrow, plotly)
├── .python-version                 # Kunci versi Python 3.12
├── .streamlit/config.toml          # Konfigurasi tema Light mode & palet
├── assets/                         # 4 tangkapan layar seragam 1280×720 (16:9)
│   ├── 01-ringkasan.png
│   ├── 02-duck-curve.png
│   ├── 03-cuaca.png
│   └── 04-biaya-kontrak.png
├── data/processed/                 # 5 tabel Parquet olahan + pipeline_summary.json
├── src/
│   ├── analytics.py                # State filter, kalkulasi KPI & agregasi per tab
│   ├── build_processed_data.py     # Pipeline pembersihan CSV mentah → Parquet
│   ├── charts.py                   # Pembangun grafik Plotly tema Light mode
│   ├── data_loader.py              # Loader @st.cache_data untuk Streamlit
│   ├── domain.py                   # Konstanta domain, musim, & palet warna
│   ├── formatting.py               # Format angka, EUR, MWh, dan bulan Indonesia
│   ├── metrics.py                  # Rumus metrik energi, imbalance & forecast error
│   └── report_summary.py           # Generator single-source-of-truth pipeline_summary.json
└── tests/                          # 33 unit & contract tests (pytest)
```

</details>
