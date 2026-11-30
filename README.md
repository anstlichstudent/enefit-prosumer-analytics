# Enefit Prosumer Analytics

Dashboard Streamlit dan laporan bisnis untuk menganalisis pelanggan panel surya (**Prosumer**) di Estonia. Analisis ini memetakan pola Duck Curve, pengaruh cuaca serta Weather Forecast Error D-1, dan simulasi Estimated Imbalance Exposure berbasis Day-Ahead Price pada 636 hari bersih (1 Sep 2021 sampai 29 Mei 2023).

## Ringkasan

Penambahan panel surya Prosumer di Estonia menurunkan beban bersih jaringan (Net Load) pada tengah hari saat Production memuncak pukul 12:00. Setelah matahari turun, Net Load melonjak cepat setiap sore hingga malam (Evening Ramp).

Saat cuaca berubah dan ramalan cuaca sehari sebelumnya (Weather Forecast Error D-1) meleset, Net Load aktual menyimpang dari pola hari sebelumnya (`t - 24 jam`). Pengelola portofolio seperti Enefit lalu menanggung risiko biaya dari Shortage maupun Surplus, terutama ketika Day-Ahead Price melonjak sampai 4.000,00 EUR/MWh pada Agustus 2022 atau turun di bawah nol pada 28 Negative Price Hour.

| KPI Utama (Skala Nasional, Pengali 1,0x) | Nilai Terverifikasi | Konteks |
|---|---:|---|
| Evening Ramp rata-rata | **24,95 MWh/hari** | Kenaikan 1 jam tertinggi 25,51 MWh/jam, puncak sore pukul 20:00 |
| Solar Export Ratio | **6,07%** | Production dibanding Installed Capacity (Residential 7,73% vs Business 4,94%) |
| Estimated Imbalance Exposure | **€19,00 jt** (€18.995.811,50) | Shortage 54,75% (€10,40 jt) vs Surplus 45,25% (€8,59 jt); rentang 0,5x sampai 2,0x: €9,50 jt hingga €37,99 jt |
| Median Day-Ahead Price | **128,41 EUR/MWh** | Puncak krisis 4.000,00 EUR/MWh; 28 Negative Price Hour (terendah -10,06 EUR/MWh) |

![Tampilan Tab 1 Ringkasan: 4 KPI utama, sidebar filter, dan grafik tren Day-Ahead Price](assets/01-ringkasan.png)

## Latar Belakang dan Pertanyaan Analisis

Enefit memasok listrik di Estonia sekaligus menyeimbangkan pasokan pasar day-ahead. Kehadiran Prosumer dari segmen rumah tangga (Residential) dan bisnis (Business) mengubah pola beban, karena mereka membeli listrik dari jaringan (Consumption) sekaligus mengirim kelebihan listrik surya ke jaringan (Production).

Analisis ini menjawab empat pertanyaan utama:

1. Kapan dan pada Customer Segment atau musim apa selisih Production dan Consumption memicu penurunan Net Load di siang hari serta Evening Ramp paling curam?
2. Faktor cuaca apa (Solar Radiation, Cloud Cover, Temperature, Snowfall, atau Rain) yang paling memengaruhi Solar Export Ratio, dan seberapa besar Weather Forecast Error D-1 menaikkan Simulated Imbalance?
3. County mana yang menyumbang Estimated Imbalance Exposure terbesar saat dihitung dengan Day-Ahead Price?
4. Bagaimana perbedaan risiko antar Contract Type (Spot, Fixed, Combined, dan General service), terutama saat krisis Agustus 2022 dan pada 28 Negative Price Hour?

## Temuan Utama

### 1. Duck Curve dan Evening Ramp (Tab 2)

![Tampilan Tab 2 Duck Curve: KPI Evening Ramp, grafik profil beban 24 jam, dan perbandingan Customer Segment](assets/02-duck-curve.png)

Di tingkat nasional, Production memuncak pukul 12:00 sebesar 18,57 MWh dan menekan Net Load ke titik terendah 11,36 MWh. Menjelang malam, Net Load naik tajam hingga puncak 32,00 MWh pada pukul 20:00 dengan Evening Ramp rata-rata 24,95 MWh/hari dan Max Hourly Ramp 25,51 MWh/jam.

Pola ini paling curam pada Spring (48,14 MWh/hari; Solar Export Ratio 10,53%) dan Summer (42,37 MWh/hari; 12,50%), jauh di atas Autumn (15,48 MWh/hari) dan Winter (2,16 MWh/hari; 0,50%). Jika dilihat per Customer Segment, Residential menyumbang 51,56% total Production (45.653,27 MWh; Solar Export Ratio 7,73%) meski hanya 13,24% Consumption. Akibatnya, Net Load rata-rata Residential menjadi negatif sepanjang pukul 09:00 sampai 16:00, dengan titik terendah -7,08 MWh pada pukul 13:00. Sebaliknya, Business menyerap mayoritas energi di jam kerja (86,76% Consumption; Solar Export Ratio 4,94%) sehingga Net Load tetap positif sepanjang hari di kisaran 18,38 sampai 29,25 MWh.

Lonjakan sore di atas 42 sampai 48 MWh/hari pada Spring dan Summer menuntut pasokan ekstra yang lebih siap pada pukul 17:00 sampai 22:00. Enefit dapat mengarahkan program pergeseran beban siang hari (seperti pemanas air, pengisian kendaraan listrik, atau baterai lokal) kepada Prosumer Residential agar listrik surya pukul 11:00 sampai 14:00 lebih banyak dipakai sendiri.

### 2. Pengaruh Cuaca dan Weather Forecast Error D-1 (Tab 3)

![Tampilan Tab 3 Cuaca: MAE ramalan D-1, grafik Solar Radiation terhadap Solar Export Ratio, dan dampak error ke Simulated Imbalance](assets/03-cuaca.png)

Pada jam siang (06:00 sampai 20:00, 143.100 observasi di 15 County daratan), radiasi matahari menjadi pendorong terkuat Solar Export Ratio (r = +0,89). Rasio ekspor naik dari 0,10% saat radiasi 0 sampai 10 W/m² menjadi 41,64% ketika radiasi melebihi 500 W/m². Tutupan awan bekerja berlawanan (r = -0,43): langit cerah 0 sampai 20% menghasilkan ekspor 18,88%, sedangkan mendung tebal 80 sampai 100% turun ke 3,22%. Salju menekan ekspor hingga 0,96% dibanding 11,19% saat kering, dan suhu hangat di atas 20 °C mencapai 26,19% seiring musim cerah.

Dari sisi ramalan D-1, rata-rata galat absolut (MAE) mencapai 17,87 poin persen untuk tutupan awan dan 31,62 W/m² untuk radiasi surya. Saat galat absolut Weather Forecast Error radiasi surya melampaui 80 W/m², rata-rata `|Simulated Imbalance|` per County melonjak 2,24× dari 0,49 MWh/jam (error 0 sampai 15 W/m²) menjadi 1,11 MWh/jam, terdiri dari Shortage 0,59 MWh/jam dan Surplus 0,51 MWh/jam.

Ketika ramalan radiasi surya D-1 meleset lebih dari 80 W/m², penyimpangan Net Load naik lebih dari dua kali lipat dan langsung memperbesar risiko Shortage serta Surplus di pasar day-ahead. Tim operasi sebaiknya menambahkan pembaruan prakiraan radiasi jangka pendek (intraday, beberapa jam sebelum pengiriman), terutama pada Spring dan Autumn saat tutupan awan cepat berubah.

### 3. Estimated Imbalance Exposure per County dan Segmen (Tab 4, panel kiri)

![Tampilan Tab 4 Biaya dan Kontrak: ringkasan Shortage vs Surplus, peringkat 15 County daratan, dan perbandingan 4 Contract Type](assets/04-biaya-kontrak.png)

Total Estimated Imbalance Exposure nasional pada pengali 1,0x mencapai €18.995.811,50 (€19,00 jt), dengan porsi Shortage 54,75% (€10,40 jt) dan Surplus 45,25% (€8,59 jt). Pada rentang pengali simulasi 0,5x sampai 2,0x, nilainya bergerak linear dari €9,50 jt hingga €37,99 jt.

Risiko ini terkonsentrasi di sedikit wilayah dan satu segmen utama. Dua County teratas saja, Harjumaa (€5,52 jt; 29,07% nasional) dan Tartumaa (€3,37 jt; 17,74% nasional), sudah mencakup 46,81% eksposur nasional (47,45% wilayah daratan). Pärnumaa menyusul di posisi ketiga (€1,60 jt; 8,42% nasional), sehingga tiga County terbesar memegang 55,23% total eksposur. Dari sisi Customer Segment, Business menyumbang 77,31% (€14,69 jt) dibanding Residential 22,69% (€4,31 jt). Sementara itu, County berkode `UNKNOWN` hanya menyumbang 1,35% (€257,1 rb).

Karena lebih dari separuh risiko berasal dari dua sampai tiga County dan segmen Business, perbaikan pemantauan meteran dan peramalan tidak perlu dibagi rata ke seluruh wilayah. Prioritaskan Harjumaa, Tartumaa, dan Pärnumaa, khususnya kelompok EIC Count Business berkapasitas besar.

### 4. Risiko Contract Type, Krisis 2022, dan 28 Negative Price Hour (Tab 1 & Tab 4, panel kanan)

Jika dipecah menurut Contract Type, kontrak Spot menanggung 75,65% seluruh Estimated Imbalance Exposure (€14,37 jt), jauh di atas Fixed (14,68%; €2,79 jt), Combined khusus Business (9,09%; €1,73 jt), dan General service (0,59%; €111,1 rb). Gabungan Business dan Spot sendiri menyumbang 58,23% eksposur nasional (€11,06 jt), sedangkan Residential dan Spot 17,42% (€3,31 jt).

Tekanan harga muncul di dua ujung ekstrem. Pada krisis gas Agustus 2022, Day-Ahead Price menyentuh puncak 4.000,00 EUR/MWh pada 17 Agu 2022 pukul 17:00 dengan median bulanan 361,92 EUR/MWh. Satu bulan itu menyumbang €2,89 jt (15,20% eksposur selama 21 bulan), dan 73,32% di antaranya (€2,12 jt) jatuh pada kontrak Spot. Di ujung lain, muncul 28 Negative Price Hour (24 jam pada Mei 2023, 2 jam April 2023, dan 2 jam Desember 2022; terendah -10,06 EUR/MWh). Sebanyak 26 dari 28 jam terjadi pada jam siang (06:00 sampai 20:00), dan 77,68% eksposurnya (€1.007,02 dari €1.296,42) berada pada kontrak Spot.

Nilai nominal 28 Negative Price Hour memang masih kecil dibanding krisis Agustus 2022, tetapi kemunculan 24 jam negatif sekaligus pada Mei 2023 menunjukkan risiko baru bagi Prosumer bertarif Spot saat produksi surya siang hari melimpah. Enefit perlu menyiapkan opsi smart curtailment atau insentif pemakaian siang hari saat Day-Ahead Price mendekati nol, sekaligus menawarkan edukasi hedging untuk pelanggan Business bertarif Spot menjelang periode harga tinggi.

## Rekomendasi Prioritas

| Saran Aksi | Target | Bukti Utama | Tujuan Praktis |
|---|---|---|---|
| Fokuskan perbaikan peramalan beban dan ekspor di wilayah utama | Harjumaa, Tartumaa, Pärnumaa (Business + Spot) | 3 County teratas mencakup 55,23% eksposur; Business + Spot mencapai 58,23% (€11,06 jt) | Menekan Shortage dan Surplus di pusat beban terbesar tanpa menyebar biaya ke wilayah kecil |
| Tambahkan pembaruan ramalan radiasi surya intraday | 15 County daratan (fokus Spring & Autumn) | Saat error radiasi D-1 di atas 80 W/m², rata-rata `|Simulated Imbalance|` naik 2,24× | Memperkecil selisih prediksi ekspor siang dan menyiapkan pasokan sore lebih awal |
| Dorong load shifting dan pemakaian mandiri jam siang | Residential (serta Business bertarif Spot) | Net Load Residential negatif pukul 09:00 sampai 16:00; 26 dari 28 Negative Price Hour terjadi siang hari | Mengurangi ekspor saat harga negatif dan meredam lonjakan beban pukul 20:00 |
| Siapkan smart curtailment dan opsi hedging tarif fleksibel | Contract Type Spot (khususnya Business) | Spot menanggung 75,65% total eksposur, 73,32% saat krisis Agu 2022, dan 77,68% pada jam negatif | Melindungi margin portofolio dan Prosumer dari lonjakan harga maupun harga negatif |

## Batasan Data dan Asumsi

- Rentang bersih mencakup 636 hari dari 1 Sep 2021 sampai 29 Mei 2023 (15.264 jam) agar seluruh tabel energi, Installed Capacity, harga, dan cuaca lengkap 24 jam dengan 100% kecocokan `client.csv`. Pemotongan 30 sampai 31 Mei 2023 menyisihkan 1 jam negatif (`2023-05-30 23:00`, -1,29 EUR/MWh), sehingga jendela bersih memuat 28 dari 29 jam negatif pada data mentah.
- Sebanyak 528 baris `target` kosong (264 pasangan unit-jam pukul 03:00 pada 4 tanggal transisi Daylight Saving Time Estonia) dan 2 jam harga kosong (`2022-03-27 02:00` dan `2023-03-26 02:00`) dibiarkan `NaN` tanpa pengisian buatan.
- County berkode `12` (`UNKNOWN`, 1 unit Business + Spot, 1,35% eksposur nasional, 0,11% Production, 1,80% Consumption) tetap masuk ke total nasional dan Duck Curve, tetapi tidak memiliki koordinat stasiun cuaca sehingga dikeluarkan dari Tab 3 dan peringkat 15 County daratan di Tab 4.
- Dataset publik tidak menyertakan biaya penalti keseimbangan aktual dari operator jaringan (TSO) maupun Enefit. Pipeline menghitung Simulated Imbalance memakai baseline `Net Load[t] - Net Load[t - 24 jam]` per `prediction_unit_id`, lalu menghitung Estimated Imbalance Exposure secara linear dengan `|Simulated Imbalance| × |Day-Ahead Price| × pengali` (0,5x sampai 2,0x, default 1,0x). Di sistem nyata, Surplus satu segmen bisa sebagian mengimbangi Shortage segmen lain.
- Dataset publik berasal dari kompetisi Kaggle [Enefit - Predict Energy Behavior of Prosumers](https://www.kaggle.com/competitions/predict-energy-behavior-of-prosumers) (sekitar 1,01 GB data mentah di `data/raw/`, tidak ikut disimpan di Git).

Seluruh definisi istilah domain mengikuti [GLOSSARY.md](GLOSSARY.md). Lisensi proyek: [MIT License](LICENSE).

## Menjalankan Aplikasi secara Lokal

Prasyarat: Python 3.12 (atau [uv](https://docs.astral.sh/uv/)). Lima tabel olahan (`data/processed/*.parquet`) sudah tersedia di repositori sehingga dashboard bisa langsung dijalankan tanpa mengunduh data mentah Kaggle.

```bash
# 1. Buat virtual environment Python 3.12 dan pasang dependensi
uv venv --python 3.12
uv pip install -r requirements.txt

# 2. Jalankan dashboard Streamlit secara lokal
uv run streamlit run app.py

# 3. Jalankan seluruh pengujian otomatis (33 test)
uv run --with pytest pytest -v
```

<details>
<summary><strong>Detail Teknis: Pipeline Data, 5 Tabel Parquet, Rumus Metrik, dan Struktur Repositori</strong></summary>

#### 1. Pembersihan dan Pemrosesan (`src/build_processed_data.py`)
- Koordinat stasiun cuaca pada `weather_station_to_county_mapping.csv` (112 titik grid) dibulatkan 1 desimal (`ROUND(..., 1)`) untuk mengatasi selisih floating-point. Hasilnya, 49 stasiun daratan cocok 100% ke 15 County daratan dan 63 titik laut dibuang.
- Pada `forecast_weather.csv`, pipeline memilih jendela D-1 (`DATE(forecast_datetime) - DATE(origin_datetime) = 1 hari`), merata-ratakan 98 duplikat transisi DST di stasiun daratan, mengalikan `cloudcover_total` dengan 100 ke skala 0 sampai 100%, dan memotong nilai radiasi negatif kecil ke 0.
- Modul `src/report_summary.py` mengekspor ringkasan angka otomatis ke `data/processed/pipeline_summary.json` sebagai acuan tunggal seluruh laporan dan dashboard.

#### 2. Skema 5 Tabel Olahan (`data/processed/`, total 19,49 MB / 18,59 MiB)
| File Parquet | Ukuran | Baris | Grain dan Kegunaan |
|---|---:|---:|---|
| `daily_unit_summary.parquet` | 1,97 MiB | 41.919 | `(date, prediction_unit_id)`: KPI nasional, filter multi-dimensi, dan peringkat 15 County |
| `monthly_hourly_profile.parquet` | 1,47 MiB | 33.384 | `(year_month, county_id, customer_segment, contract_type, hour)`: profil Duck Curve 24 jam |
| `hourly_county_weather.parquet` | 9,61 MiB | 228.960 | `(datetime, county_id)` untuk 15 County daratan: faktor cuaca dan Weather Forecast Error siang (06:00 sampai 20:00) |
| `hourly_market_context.parquet` | 0,86 MiB | 15.264 | `(datetime)` nasional: tren Day-Ahead Price, harga gas acuan, puncak 4.000 EUR/MWh, dan 28 Negative Price Hour |
| `hourly_contract_segment.parquet` | 4,68 MiB | 106.848 | `(datetime, customer_segment, contract_type)`: 7 kombinasi segmen dan kontrak, Evening Ramp, serta Negative Price Hour |

#### 3. Rumus Metrik Inti (`src/metrics.py`)
- `Net Load (MWh) = Consumption (MWh) - Production (MWh)`
- `Solar Export Ratio (%) = (Production (kWh) / Installed Capacity (kW)) × 100%` (ditimbang dengan `capacity_kw_hours` pada agregasi)
- `Evening Ramp (MWh/hari) = max(Net Load pukul 17:00-22:00) - min(Net Load pukul 10:00-15:00)` pada hari yang sama
- `Simulated Imbalance (MWh) = Net Load[t] - Net Load[t - 24 jam]` (pencocokan timestamp eksak per `prediction_unit_id`; nilai `> 0` berarti Shortage dan `< 0` berarti Surplus)
- `Estimated Imbalance Exposure (EUR) = |Simulated Imbalance (MWh)| × |Day-Ahead Price (EUR/MWh)| × pengali`
- `Weather Forecast Error = Forecast (D-1) - Actual` pada jam siang 06:00 sampai 20:00

#### 4. Struktur Repositori
```text
├── app.py                          # Dashboard Streamlit 4 tab, sidebar filter, & tombol skenario cepat
├── GLOSSARY.md                     # Kamus 19 istilah domain baku
├── LICENSE                         # Lisensi MIT
├── requirements.txt                # Dependensi ringan (streamlit, pandas, pyarrow, plotly)
├── .python-version                 # Kunci versi Python 3.12
├── .streamlit/config.toml          # Konfigurasi tema terang, tipografi Poppins/Inter, & palet
├── assets/                         # 4 tangkapan layar seragam 1600×900 (16:9)
│   ├── 01-ringkasan.png
│   ├── 02-duck-curve.png
│   ├── 03-cuaca.png
│   └── 04-biaya-kontrak.png
├── data/processed/                 # 5 tabel Parquet olahan + pipeline_summary.json
├── src/
│   ├── analytics.py                # State filter, kalkulasi KPI, & agregasi per tab
│   ├── build_processed_data.py     # Pipeline pembersihan CSV mentah ke Parquet
│   ├── charts.py                   # Pembuat grafik Plotly bertema terang
│   ├── data_loader.py              # Loader @st.cache_data untuk Streamlit
│   ├── domain.py                   # Konstanta domain, musim Estonia, & palet warna
│   ├── formatting.py               # Format angka, EUR, MWh, dan bulan Indonesia
│   ├── metrics.py                  # Rumus metrik energi, imbalance, & forecast error
│   └── report_summary.py           # Generator acuan angka pipeline_summary.json
└── tests/                          # 33 unit & contract tests (pytest)
```

</details>
