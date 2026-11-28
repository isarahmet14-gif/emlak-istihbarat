import os
import re
import glob
from datetime import datetime, timezone, timedelta
import pandas as pd
import numpy as np
import streamlit as st

# --- AYARLAR ---
ABONE_SIFRESI = st.secrets.get("ABONE_SIFRESI", "emlak2026")
ADMIN_SIFRESI = st.secrets.get("ADMIN_SIFRESI", "admin2026")
UCRETSIZ_ETKILESIM_LIMITI = 2
AKTIF_TASARIM = "Tasarım 3 (Editoryal Finans)"

st.set_page_config(
    page_title="Konut & Kira Getiri Endeksi",
    layout="wide",
    initial_sidebar_state="expanded"
)

# --- TASARIM 3: EDİTORYAL & FİNANSAL STİL ---
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

    html, body, [class*="css"] {
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
    }

    .block-container {
        padding-top: 2.2rem;
        padding-bottom: 4rem;
        max-width: 1280px;
    }

    .editorial-header {
        border-bottom: 1px solid rgba(128, 128, 128, 0.25);
        padding-bottom: 1.2rem;
        margin-bottom: 1.5rem;
        display: flex;
        justify-content: space-between;
        align-items: flex-end;
        flex-wrap: wrap;
        gap: 1rem;
    }
    .brand-kicker {
        font-size: 0.75rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        color: #2563eb;
        margin-bottom: 0.3rem;
    }
    .editorial-title {
        font-size: 1.85rem;
        font-weight: 700;
        letter-spacing: -0.025em;
        margin: 0;
        line-height: 1.2;
    }
    .editorial-subtitle {
        font-size: 0.92rem;
        opacity: 0.72;
        margin-top: 0.35rem;
        margin-bottom: 0;
    }

    .pill-active {
        font-size: 0.78rem;
        font-weight: 500;
        padding: 4px 12px;
        border-radius: 6px;
        background-color: rgba(22, 163, 74, 0.12);
        color: #16a34a;
        border: 1px solid rgba(22, 163, 74, 0.25);
    }
    .pill-guest {
        font-size: 0.78rem;
        font-weight: 500;
        padding: 4px 12px;
        border-radius: 6px;
        background-color: rgba(217, 119, 6, 0.12);
        color: #d97706;
        border: 1px solid rgba(217, 119, 6, 0.25);
    }

    div[data-testid="stMetric"] {
        background-color: rgba(128, 128, 128, 0.04);
        border: 1px solid rgba(128, 128, 128, 0.18);
        border-radius: 8px;
        padding: 1rem 1.15rem;
    }
    div[data-testid="stMetricLabel"] {
        font-size: 0.8rem !important;
        font-weight: 500 !important;
        opacity: 0.75;
    }
    div[data-testid="stMetricValue"] {
        font-size: 1.55rem !important;
        font-weight: 700 !important;
        font-variant-numeric: tabular-nums;
        letter-spacing: -0.02em;
    }

    .market-note {
        border-left: 3px solid #2563eb;
        background-color: rgba(37, 99, 235, 0.05);
        padding: 0.85rem 1.1rem;
        border-radius: 0 6px 6px 0;
        font-size: 0.9rem;
        line-height: 1.5;
        margin-bottom: 1.4rem;
    }
    .market-note-title {
        font-weight: 600;
        font-size: 0.8rem;
        text-transform: uppercase;
        letter-spacing: 0.04em;
        color: #2563eb;
        display: block;
        margin-bottom: 0.25rem;
    }

    .subtle-footer {
        position: fixed;
        bottom: 12px;
        right: 16px;
        background-color: var(--background-color);
        border: 1px solid rgba(128, 128, 128, 0.25);
        border-radius: 6px;
        padding: 5px 11px;
        font-size: 0.74rem;
        opacity: 0.85;
        z-index: 9999;
        font-variant-numeric: tabular-nums;
    }
</style>
""", unsafe_allow_html=True)

# --- TARİH VE SON VERİ GÜNCELLEME ZAMANI ---
tr_saat_dilimi = timezone(timedelta(hours=3))
simdi_tr = datetime.now(tr_saat_dilimi)
tarih_metni = simdi_tr.strftime("%d.%m.%Y %H:%M")

csv_dosyalari = glob.glob("*.csv")
if csv_dosyalari:
    en_son_zaman = max(os.path.getmtime(f) for f in csv_dosyalari)
    veri_guncelleme = datetime.fromtimestamp(en_son_zaman, tz=tr_saat_dilimi).strftime("%d.%m.%Y %H:%M")
else:
    veri_guncelleme = tarih_metni

st.markdown(f"""
<div class="subtle-footer">
    Veri Güncelleme: <strong>{veri_guncelleme}</strong> &nbsp;·&nbsp; {tarih_metni} TSİ
</div>
""", unsafe_allow_html=True)

# --- OTURUM VE ETKİLEŞİM TAKİBİ ---
if "giris_yapildi" not in st.session_state:
    st.session_state["giris_yapildi"] = False
if "admin_modu" not in st.session_state:
    st.session_state["admin_modu"] = False
if "etkilesim" not in st.session_state:
    st.session_state["etkilesim"] = 0

def etkilesim_artir():
    if not st.session_state["giris_yapildi"]:
        st.session_state["etkilesim"] += 1

# --- VERİ TEMİZLEME VE KONUM AYRIŞTIRMA ---
def sayi_temizle(deger):
    if pd.isna(deger):
        return np.nan
    rakamlar = re.sub(r"[^\d]", "", str(deger))
    return float(rakamlar) if rakamlar else np.nan

def sutun_bul(df, desen, isim_ipucu=None, min_deger=None):
    if isim_ipucu:
        for col in df.columns:
            if isim_ipucu in col.lower():
                if min_deger is not None:
                    if df[col].apply(sayi_temizle).median() >= min_deger:
                        return df[col]
                else:
                    return df[col]
    for col in df.columns:
        ornekler = df[col].dropna().astype(str).head(15).tolist()
        if any(re.search(desen, x, re.IGNORECASE) for x in ornekler):
            if min_deger is not None:
                if df[col].apply(sayi_temizle).median() >= min_deger:
                    return df[col]
            else:
                return df[col]
    return pd.Series([np.nan] * len(df))

def konum_ayristir(konum_str):
    if pd.isna(konum_str) or "/" not in str(konum_str):
        return "Bilinmiyor", "Bilinmiyor", "Bilinmiyor"
    parcalar = [p.strip() for p in str(konum_str).split("/")]
    sehir = parcalar[0] if len(parcalar) >= 1 else "Bilinmiyor"
    ilce = parcalar[1] if len(parcalar) >= 2 else "Merkez"
    mahalle = parcalar[-1] if len(parcalar) >= 3 else "Bilinmiyor"
    return sehir, ilce, mahalle

def csv_isle(ham_df, dosya_adi=""):
    df = pd.DataFrame()
    df["link"] = sutun_bul(ham_df, r"hepsiemlak\.com", "href")
    df["baslik"] = sutun_bul(ham_df, r".{15,}", "title")
    df["fiyat"] = sutun_bul(ham_df, r"\d{1,3}(\.\d{3})+", "price", min_deger=3000).apply(sayi_temizle)
    df["m2"] = sutun_bul(ham_df, r"\d+\s*m²", "spec-item 3").apply(sayi_temizle)
    df["oda"] = sutun_bul(ham_df, r"\d+\s*\+\s*\d+", "spec-item 2")
    df["bina_yasi"] = sutun_bul(ham_df, r"(Yaşında|Sıfır Bina)", "spec-item 4")

    konum_serisi = sutun_bul(ham_df, r"/", "location")
    ayrilmis = konum_serisi.apply(konum_ayristir)
    df["sehir"] = [x[0] for x in ayrilmis]
    df["ilce"] = [x[1] for x in ayrilmis]
    df["mahalle"] = [x[2] for x in ayrilmis]

    df["tip"] = df["link"].apply(
        lambda x: "Kiralık" if "kiralik" in (str(x) + " " + dosya_adi).lower() else "Satılık"
    )
    df = df[~df["link"].astype(str).str.contains("villa|arsa|isyeri|mustakil", case=False, na=False)]
    return df

def yerel_verileri_yukle():
    dosyalar = glob.glob("*.csv")
    tum_listeler = []
    for dosya in dosyalar:
        ham = pd.read_csv(dosya, dtype=str)
        tum_listeler.append(csv_isle(ham, dosya))
    if not tum_listeler:
        return pd.DataFrame()
    return temizle_ve_birlestir(tum_listeler)

def temizle_ve_birlestir(liste):
    veri = pd.concat(liste, ignore_index=True).drop_duplicates(subset=["link"])
    daireler = veri.dropna(subset=["fiyat", "m2"]).copy()
    daireler = daireler[(daireler["m2"] >= 30) & (daireler["m2"] <= 500) & (daireler["fiyat"] >= 3000)]
    daireler["m2_fiyat"] = (daireler["fiyat"] / daireler["m2"]).round(0)
    return daireler

# --- KİLİT EKRANI ---
if not st.session_state["giris_yapildi"] and st.session_state["etkilesim"] > UCRETSIZ_ETKILESIM_LIMITI:
    st.markdown("""
    <div class="editorial-header">
        <div>
            <div class="brand-kicker">Abone Erişimi</div>
            <h1 class="editorial-title">Ücretsiz önizleme sınırına ulaştınız</h1>
            <p class="editorial-subtitle">Şehir ve ilçe bazlı filtrelemeye devam etmek, ilan bağlantılarını açmak ve mahalle amortisman tablolarını incelemek için erişim şifrenizi girin.</p>
        </div>
    </div>
    """, unsafe_allow_html=True)

    col_g1, col_g2 = st.columns([1, 2])
    with col_g1:
        girilen_sifre = st.text_input("Erişim Şifresi", type="password", placeholder="Bülten şifreniz")
        if st.button("Devam Et", type="primary", use_container_width=True):
            if girilen_sifre == ABONE_SIFRESI:
                st.session_state["giris_yapildi"] = True
                st.rerun()
            elif girilen_sifre == ADMIN_SIFRESI:
                st.session_state["giris_yapildi"] = True
                st.session_state["admin_modu"] = True
                st.rerun()
            else:
                st.error("Şifre doğrulanamadı. Güncel şifre haftalık bülten e-postanızın alt bölümünde yer alır.")
    st.stop()

# --- ÜST BAŞLIK ---
if not st.session_state["giris_yapildi"]:
    kalan = max(0, UCRETSIZ_ETKILESIM_LIMITI - st.session_state["etkilesim"])
    durum_rozeti = f'<span class="pill-guest">Önizleme Modu · Kalan filtreleme hakkı: {kalan}</span>'
elif st.session_state["admin_modu"]:
    durum_rozeti = '<span class="pill-active">Yönetici Oturumu · Tam Erişim</span>'
else:
    durum_rozeti = '<span class="pill-active">Abone Oturumu · Tam Erişim</span>'

st.markdown(f"""
<div class="editorial-header">
    <div>
        <div class="brand-kicker">Bölgesel Gayrimenkul Veri Bülteni</div>
        <h1 class="editorial-title">Konut & Kira Getiri Endeksi</h1>
        <p class="editorial-subtitle">İlan verilerinden medyan metrekare fiyat sapmaları ve mahalle bazlı geri dönüş süreleri</p>
    </div>
    <div>{durum_rozeti}</div>
</div>
""", unsafe_allow_html=True)

df = yerel_verileri_yukle()

# --- SOL KONTROL PANELİ ---
st.sidebar.header("Bölge Seçimi")

if not df.empty and "sehir" in df.columns:
    sehir_listesi = sorted(df["sehir"].unique())
    secilen_sehir = st.sidebar.selectbox("İl", options=sehir_listesi, on_change=etkilesim_artir)

    sehir_df = df[df["sehir"] == secilen_sehir]
    ilce_listesi = sorted(sehir_df["ilce"].unique())
    secilen_ilceler = st.sidebar.multiselect("İlçe", options=ilce_listesi, placeholder="Tüm ilçeler", on_change=etkilesim_artir)

    ilce_df = sehir_df[sehir_df["ilce"].isin(secilen_ilceler)] if secilen_ilceler else sehir_df
    mahalle_listesi = sorted(ilce_df["mahalle"].unique())
    secilen_mahalleler = st.sidebar.multiselect("Mahalle", options=mahalle_listesi, placeholder="Tüm mahalleler", on_change=etkilesim_artir)

    secilen_odalar = st.sidebar.multiselect("Oda Sayısı", options=sorted(ilce_df["oda"].dropna().unique()), placeholder="Tümü", on_change=etkilesim_artir)
    max_butce = st.sidebar.number_input("Maksimum Satış Bütçesi (TL)", min_value=0, step=250000, value=0, help="0 bırakıldığında sınır uygulanmaz", on_change=etkilesim_artir)
else:
    secilen_sehir = "Bilinmiyor"
    secilen_ilceler, secilen_mahalleler, secilen_odalar, max_butce = [], [], [], 0

# Sol Menü Abone / Yönetici Giriş Kutusu
if not st.session_state["giris_yapildi"]:
    st.sidebar.markdown("---")
    st.sidebar.subheader("Abone Girişi")
    yan_sifre = st.sidebar.text_input("Şifre", type="password", key="yan_sifre_input", placeholder="Erişim şifresi")
    if st.sidebar.button("Oturum Aç", use_container_width=True):
        if yan_sifre == ABONE_SIFRESI:
            st.session_state["giris_yapildi"] = True
            st.rerun()
        elif yan_sifre == ADMIN_SIFRESI:
            st.session_state["giris_yapildi"] = True
            st.session_state["admin_modu"] = True
            st.rerun()
        else:
            st.sidebar.error("Geçersiz şifre")

st.sidebar.markdown("---")
st.sidebar.subheader("Piyasa Notu")
editor_notu = st.sidebar.text_area(
    "Haftalık değerlendirme metni",
    "Seçili bölgedeki güncel satılık ve kiralık ilanlar taranmıştır. Amortisman süresi 12 yılın altında kalan mahalleler nakit akışı açısından öne çıkmaktadır.",
    label_visibility="collapsed"
)

# Sadece Yönetici Şifresi Girildiğinde Açılır
if st.session_state.get("admin_modu", False):
    with st.sidebar.expander("Veri Güncelleme (Yönetici)", expanded=True):
        yuklenen_dosyalar = st.file_uploader("CSV dosyası yükleyin", type="csv", accept_multiple_files=True)
        if yuklenen_dosyalar:
            ek_liste = [csv_isle(pd.read_csv(f, dtype=str), f.name) for f in yuklenen_dosyalar]
            df = temizle_ve_birlestir(ek_liste)
            st.success(f"{len(df)} kayıt işlendi.")

st.sidebar.markdown("---")
st.sidebar.caption(f"Sürüm: {AKTIF_TASARIM}")

if df.empty or "sehir" not in df.columns:
    st.error("Veri kaynağı bulunamadı. Klasöre CSV dosyası ekleyin.")
    st.stop()

# Filtreleme Uygula
filtreli_df = df[df["sehir"] == secilen_sehir].copy()
if secilen_ilceler:
    filtreli_df = filtreli_df[filtreli_df["ilce"].isin(secilen_ilceler)]
if secilen_mahalleler:
    filtreli_df = filtreli_df[filtreli_df["mahalle"].isin(secilen_mahalleler)]
if secilen_odalar:
    filtreli_df = filtreli_df[filtreli_df["oda"].isin(secilen_odalar)]

satilik = filtreli_df[filtreli_df["tip"] == "Satılık"].copy()
if max_butce > 0:
    satilik = satilik[satilik["fiyat"] <= max_butce]
kiralik = filtreli_df[filtreli_df["tip"] == "Kiralık"].copy()

bolge_baslik = f"{secilen_sehir}" + (f" / {', '.join(secilen_ilceler)}" if secilen_ilceler else " — Tüm İlçeler")
st.markdown(f"#### {bolge_baslik}")
st.markdown(f'<div class="market-note"><span class="market-note-title">Haftalık Piyasa Notu</span>{editor_notu}</div>', unsafe_allow_html=True)

# Üst KPI Kartları
col1, col2, col3, col4 = st.columns(4)
col1.metric("Örneklem Hacmi", f"{len(satilik) + len(kiralik)} İlan", f"{len(satilik)} satılık, {len(kiralik)} kiralık")
col2.metric("Medyan Satılık Birim", f"{satilik['m2_fiyat'].median():,.0f} TL/m²" if not satilik.empty else "-")
col3.metric("Medyan Aylık Kira", f"{kiralik['fiyat'].median():,.0f} TL" if not kiralik.empty else "-")
col4.metric("Medyan Kiralık Birim", f"{kiralik['m2_fiyat'].median():,.0f} TL/m²" if not kiralik.empty else "-")

st.markdown("<br>", unsafe_allow_html=True)

secilen_sekme = st.radio(
    "Görünüm",
    ["Satılık Fırsatlar", "Kiralık Fırsatlar", "Amortisman & Getiri", "Getiri Hesaplayıcı"],
    horizontal=True,
    label_visibility="collapsed",
    on_change=etkilesim_artir
)

st.markdown("---")

if secilen_sekme == "Satılık Fırsatlar":
    st.subheader(f"{secilen_sehir} Medyanının Altında Fiyatlanan Satılık Konutlar")
    if not satilik.empty:
        genel_medyan = satilik["m2_fiyat"].median()
        satilik["Sapma (%)"] = (((satilik["m2_fiyat"] - genel_medyan) / genel_medyan) * 100).round(1)
        firsatlar = satilik.sort_values("m2_fiyat").head(15).copy()

        if not st.session_state["giris_yapildi"]:
            firsatlar["link"] = "Abone erişimi gerekli"
            st.dataframe(
                firsatlar[["ilce", "mahalle", "oda", "m2", "fiyat", "m2_fiyat", "Sapma (%)", "bina_yasi", "link"]],
                column_config={
                    "ilce": "İlçe",
                    "mahalle": "Mahalle",
                    "oda": "Oda",
                    "m2": "Brüt m²",
                    "fiyat": st.column_config.NumberColumn("Fiyat", format="%d TL"),
                    "m2_fiyat": st.column_config.NumberColumn("Birim Fiyat", format="%d TL/m²"),
                    "bina_yasi": "Bina Yaşı",
                    "link": "İlan Bağlantısı",
                },
                hide_index=True,
                use_container_width=True
            )
        else:
            st.dataframe(
                firsatlar[["ilce", "mahalle", "oda", "m2", "fiyat", "m2_fiyat", "Sapma (%)", "bina_yasi", "link"]],
                column_config={
                    "ilce": "İlçe",
                    "mahalle": "Mahalle",
                    "oda": "Oda",
                    "m2": "Brüt m²",
                    "fiyat": st.column_config.NumberColumn("Fiyat", format="%d TL"),
                    "m2_fiyat": st.column_config.NumberColumn("Birim Fiyat", format="%d TL/m²"),
                    "bina_yasi": "Bina Yaşı",
                    "link": st.column_config.LinkColumn("İlan Bağlantısı", display_text="İlanı Görüntüle"),
                },
                hide_index=True,
                use_container_width=True
            )

elif secilen_sekme == "Kiralık Fırsatlar":
    st.subheader(f"{secilen_sehir} Medyanının Altında Fiyatlanan Kiralık Konutlar")
    if not kiralik.empty:
        kira_medyan_m2 = kiralik["m2_fiyat"].median()
        kiralik["Sapma (%)"] = (((kiralik["m2_fiyat"] - kira_medyan_m2) / kira_medyan_m2) * 100).round(1)
        kira_firsatlar = kiralik.sort_values("m2_fiyat").head(15).copy()

        if not st.session_state["giris_yapildi"]:
            kira_firsatlar["link"] = "Abone erişimi gerekli"
            st.dataframe(
                kira_firsatlar[["ilce", "mahalle", "oda", "m2", "fiyat", "m2_fiyat", "Sapma (%)", "bina_yasi", "link"]],
                column_config={
                    "ilce": "İlçe",
                    "mahalle": "Mahalle",
                    "oda": "Oda",
                    "m2": "Brüt m²",
                    "fiyat": st.column_config.NumberColumn("Aylık Kira", format="%d TL"),
                    "m2_fiyat": st.column_config.NumberColumn("Birim Kira", format="%d TL/m²"),
                    "bina_yasi": "Bina Yaşı",
                    "link": "İlan Bağlantısı",
                },
                hide_index=True,
                use_container_width=True
            )
        else:
            st.dataframe(
                kira_firsatlar[["ilce", "mahalle", "oda", "m2", "fiyat", "m2_fiyat", "Sapma (%)", "bina_yasi", "link"]],
                column_config={
                    "ilce": "İlçe",
                    "mahalle": "Mahalle",
                    "oda": "Oda",
                    "m2": "Brüt m²",
                    "fiyat": st.column_config.NumberColumn("Aylık Kira", format="%d TL"),
                    "m2_fiyat": st.column_config.NumberColumn("Birim Kira", format="%d TL/m²"),
                    "bina_yasi": "Bina Yaşı",
                    "link": st.column_config.LinkColumn("İlan Bağlantısı", display_text="İlanı Görüntüle"),
                },
                hide_index=True,
                use_container_width=True
            )

elif secilen_sekme == "Amortisman & Getiri":
    st.subheader(f"{secilen_sehir} — Mahalle Bazlı Geri Dönüş Süresi")
    if not satilik.empty and not kiralik.empty:
        satilik["bolge"] = satilik["ilce"] + " / " + satilik["mahalle"]
        kiralik["bolge"] = kiralik["ilce"] + " / " + kiralik["mahalle"]

        sat_mah = satilik.groupby("bolge")["m2_fiyat"].median()
        kir_mah = kiralik.groupby("bolge")["m2_fiyat"].median()
        karsilastirma = pd.DataFrame({"Satılık (TL/m²)": sat_mah, "Kiralık (TL/m²)": kir_mah}).dropna()

        if not karsilastirma.empty:
            karsilastirma["Amortisman (Yıl)"] = (karsilastirma["Satılık (TL/m²)"] / (karsilastirma["Kiralık (TL/m²)"] * 12)).round(1)
            karsilastirma["Brüt Getiri (%)"] = ((1 / karsilastirma["Amortisman (Yıl)"]) * 100).round(1)
            karsilastirma = karsilastirma.sort_values("Amortisman (Yıl)")

            c1, c2 = st.columns([1.25, 1])
            with c1:
                st.dataframe(karsilastirma, use_container_width=True)
            with c2:
                st.caption("Amortisman Süresi Karşılaştırması (Yıl)")
                st.bar_chart(karsilastirma["Amortisman (Yıl)"], color="#2563eb")
        else:
            st.info("Seçilen filtrelerde hem satılık hem kiralık ilanı bulunan ortak mahalle eşleşmedi.")

elif secilen_sekme == "Getiri Hesaplayıcı":
    st.subheader("Yatırım & Amortisman Hesaplayıcı")
    sc1, sc2, sc3 = st.columns(3)
    ev_fiyati = sc1.number_input("Satın Alma Bedeli (TL)", min_value=500000, max_value=100000000, value=3250000, step=100000, on_change=etkilesim_artir)
    aylik_kira = sc2.number_input("Aylık Kira Beklentisi (TL)", min_value=3000, max_value=300000, value=25000, step=1000, on_change=etkilesim_artir)
    tadilat_masrafi = sc3.number_input("Tapu ve Tadilat Gideri (TL)", min_value=0, max_value=10000000, value=150000, step=25000, on_change=etkilesim_artir)

    toplam_maliyet = ev_fiyati + tadilat_masrafi
    yillik_kira = aylik_kira * 12
    amortisman = toplam_maliyet / yillik_kira
    brut_getiri = (yillik_kira / toplam_maliyet) * 100

    rc1, rc2, rc3 = st.columns(3)
    rc1.metric("Toplam Maliyet", f"{toplam_maliyet:,.0f} TL")
    rc2.metric("Amortisman Süresi", f"{amortisman:.1f} Yıl", "15 yıl altı verimli" if amortisman < 15 else "15 yıl üzeri")
    rc3.metric("Yıllık Brüt Getiri", f"%{brut_getiri:.1f}")
