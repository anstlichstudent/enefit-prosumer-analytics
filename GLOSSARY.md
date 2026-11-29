# Enefit Prosumer Analytics

Kamus istilah untuk analisis perilaku pelanggan panel surya (**Prosumer**) di Estonia serta simulasi dampak biaya akibat ketidakseimbangan listrik di jaringan.

## Language

### Pelanggan & Wilayah

**Prosumer**:
Pelanggan listrik yang punya panel surya di tempatnya, sehingga bisa mengirim listrik ke jaringan (**Production**) sekaligus membeli listrik dari jaringan (**Consumption**).
_Avoid_: Pengguna, konsumen biasa, klien

**Customer Segment**:
Kelompok jenis **Prosumer**, yaitu rumah tangga (*Residential*) dan bisnis (*Business*).
_Avoid_: Tipe user, kategori akun

**Contract Type**:
Jenis paket tarif listrik yang dipilih **Prosumer**, yaitu *Spot*, *Fixed*, *Combined*, atau *General service*.
_Avoid_: Paket produk, skema langganan

**County**:
Wilayah atau daerah administratif di Estonia (terdiri dari 15 wilayah daratan ditambah kode `UNKNOWN` untuk unit tanpa lokasi).
_Avoid_: Kota, provinsi, area

**EIC Count**:
Jumlah titik meteran pelanggan aktif yang tergabung dalam satu kelompok **Prosumer**.
_Avoid_: Jumlah orang, populasi pelanggan

### Listrik & Panel Surya

**Installed Capacity**:
Total daya maksimal panel surya yang terpasang (dalam kW) pada suatu kelompok **Prosumer**.
_Avoid_: Kapasitas baterai, daya listrik rumah

**Production**:
Jumlah listrik dari panel surya (dalam kWh/MWh) yang dikirim ke jaringan dan tercatat di meteran, tidak termasuk listrik yang langsung dipakai sendiri di lokasi.
_Avoid_: Total pembangkitan atap, output mentah panel, generasi

**Consumption**:
Jumlah listrik (dalam kWh/MWh) yang dibeli **Prosumer** dari jaringan dan tercatat di meteran.
_Avoid_: Pemakaian total, demand kotor

**Net Load**:
Selisih antara **Consumption** dikurangi **Production** pada jam tertentu; angka positif berarti jaringan harus memasok listrik, sedangkan angka negatif berarti **Prosumer** mengirim kelebihan listrik ke jaringan.
_Avoid_: Beban bersih mentah, net consumption, saldo listrik

**Duck Curve**:
Pola grafik **Net Load** dalam sehari yang turun rendah di siang hari saat **Production** panel surya tinggi, lalu menanjak tajam saat sore menjelang malam.
_Avoid_: Kurva harian, grafik siang-malam

**Evening Ramp**:
Besarnya lonjakan **Net Load** dari titik terendah di siang hari ke titik tertinggi di sore atau malam hari pada hari yang sama.
_Avoid_: Lonjakan malam, puncak beban sore

**Solar Export Ratio**:
Persentase **Production** per jam dibandingkan **Installed Capacity**; menunjukkan seberapa besar kapasitas panel yang terekspor ke jaringan, bukan total listrik yang dihasilkan panel sebelum dipakai sendiri.
_Avoid_: Capacity Factor, efisiensi panel surya

### Cuaca

**Weather Forecast Error**:
Selisih antara ramalan cuaca yang dibuat satu hari sebelumnya dikurangi cuaca asli yang terjadi pada jam tersebut.
_Avoid_: Kesalahan sensor cuaca, selisih data cuaca

### Harga Listrik & Simulasi Imbalance

**Day-Ahead Price**:
Harga pasar listrik per jam (dalam EUR/MWh) di Estonia yang ditetapkan satu hari sebelumnya.
_Avoid_: Harga listrik aktual, tarif PLN, tarif penalti resmi

**Negative Price Hour**:
Jam ketika **Day-Ahead Price** turun sampai di bawah nol EUR/MWh karena pasokan listrik di pasar sedang berlebih.
_Avoid_: Harga error, data harga rusak

**Simulated Imbalance**:
Selisih antara **Net Load** asli pada suatu jam dibandingkan **Net Load** pada jam yang sama di hari sebelumnya sebagai perkiraan sederhana.
_Avoid_: Imbalance resmi Enefit, error model ML, penyimpangan TSO

**Shortage**:
Kondisi **Simulated Imbalance** bernilai positif, artinya kebutuhan bersih jaringan lebih tinggi dari perkiraan kemarin sehingga pasokan kurang.
_Avoid_: Defisit pelanggan, listrik padam

**Surplus**:
Kondisi **Simulated Imbalance** bernilai negatif, artinya kebutuhan bersih jaringan lebih rendah dari perkiraan kemarin sehingga pasokan berlebih.
_Avoid_: Keuntungan listrik, sisa pemakaian

**Estimated Imbalance Exposure**:
Perkiraan besarnya nilai risiko keuangan (dalam EUR) dari **Simulated Imbalance** yang dikalikan dengan **Day-Ahead Price** pada jam tersebut.
_Avoid_: Kerugian resmi Enefit, denda TSO, biaya penalti aktual
