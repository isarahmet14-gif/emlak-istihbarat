import io
import os
import re
import glob
from datetime import datetime
import pandas as pd
import numpy as np
import streamlit as st

# ---------------------------------------------------------
# 1. SAYFA VE GÜVENLİK AYARLARI
# ---------------------------------------------------------
st.set_page_config(
    page_title="Konut & Kira Getiri Endeksi",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

ABONE_SIFRESI = st.secrets.get("ABONE_SIFRESI", "emlak2026")
ADMIN_SIFRESI = st.secrets.get("ADMIN_SIFRESI", "admin2026")

NOT_DOSYASI = "not.txt"
VARSAYILAN_NOT = (
    "Seçili bölgedeki güncel satılık ve kiralık ilanlar taranmıştır. "
    "Amortisman süresi 12 yılın altında kalan mahalleler nakit akışı açısından öne çıkmaktadır."
)

def piyasa_notunu_oku():
    if os.path.exists(NOT_DOSYASI):
        try:
            with open(NOT_DOSYASI, "r", encoding="utf-8") as f:
                icerik = f.read().strip()
                if icerik:
                    return icerik
        except Exception:
            pass
    return VARSAYILAN_NOT

if "abone_giris" not in st.session_state:
    st.session_state["abone_giris"] = False
if "admin_giris" not in st.session_state:
    st.session_state["admin_giris"] = False
if "filtre_sayaci" not in st.session_state:
    st.session_state["filtre_sayaci"] = 0
if "son_filtre_imzasi" not in st.session_state:
    st.session_state["son_filtre_imzasi"] = None
if "piyasa_notu" not in st.session_state:
    st.session_state["piyasa_notu"] = piyasa_notunu_oku()

# ---------------------------------------------------------
# 2. STİL (KOYU TEMA & KURUMSAL BÜLTEN GÖRÜNÜMÜ)
# ---------------------------------------------------------
st.markdown("""
<style>
    .ust-etiket {
        color: #3b82f6;
        font-size: 0.78rem;
        font-weight: 700;
        letter-spacing: 0.08em;
        text-transform: uppercase;
        margin-bottom: 4px;
    }
    .ana-baslik {
        font-size: 2.3rem;
        font-weight: 800;
        margin: 0 0 6px 0;
        line-height: 1.15;
    }
    .alt-aciklama {
        color: #9ca3af;
        font-size: 0.98rem;
        margin-bottom: 18px;
    }
    .onizleme-rozet {
        background-color: rgba(245, 158, 11, 0.14);
        border: 1px solid rgba(245, 158, 11, 0.45);
        color: #fbbf24;
        padding: 6px 12px;
        border-radius: 6px;
        font-size: 0.82rem;
        font-weight: 600;
        display: inline-block;
        margin-top: 12px;
    }
    .abone-rozet {
        background-color: rgba(16, 185, 129, 0.14);
        border: 1px solid rgba(16, 185, 129, 0.45);
        color: #34d399;
        padding: 6px 12px;
        border-radius: 6px;
        font-size: 0.82rem;
        font-weight: 600;
        display: inline-block;
        margin-top: 12px;
    }
    .piyasa-notu-kutu {
        background-color: #111827;
        border: 1px solid #1f2937;
        border-left: 4px solid #3b82f6;
        border-radius: 8px;
        padding: 14px 18px;
        margin: 14px 0 20px 0;
    }
    .piyasa-notu-baslik {
        color: #3b82f6;
        font-size: 0.76rem;
        font-weight: 700;
        letter-spacing: 0.06em;
        text-transform: uppercase;
        margin-bottom: 6px;
    }
    .piyasa-notu-metin {
        color: #e5e7eb;
        font-size: 0.93rem;
        line-height: 1.5;
        margin: 0;
    }
    .metrik-kart {
        background-color: #14171f;
        border: 1px solid #262b36;
        border-radius: 10px;
        padding: 16px 18px;
        height: 100%;
    }
    .metrik-etiket {
        color: #9ca3af;
        font-size: 0.82rem;
        margin-bottom: 6px;
    }
    .metrik-deger {
        font-size: 1.65rem;
        font-weight: 700;
        color: #f9fafb;
        margin-bottom: 4px;
    }
    .metrik-alt {
        background-color: rgba(16, 185, 129, 0.14);
        color: #34d399;
        font-size: 0.78rem;
        padding: 3px 8px;
        border-radius: 5px;
        display: inline-block;
    }
    .subtle-footer {
        position: fixed;
        bottom: 10px;
        right: 175px;
        font-size: 0.75rem;
        color: #6b7280;
        z-index: 999;
    }
</style>
""", unsafe_allow_html=True)

# ---------------------------------------------------------
# 3. SATIR BAZLI AKILLI AYRIŞTIRMA VE TEKİLLEŞTİRME MOTORU
# ---------------------------------------------------------
TR_SLUGS = {
    "karaman": "Karaman", "merkez": "Merkez", "morcali": "Morcalı",
    "celtek": "Çeltek", "seyh-samil": "Şeyh Şamil", "hacicelal": "Hacıcelal",
    "tahsin-unal": "Tahsin Ünal", "valide-sultan": "Valide Sultan",
    "yenisehir": "Yenişehir", "yunus-emre": "Yunus Emre", "pirireis": "Piri Reis",
    "gevhertat": "Gevher Hatun", "gevher-hatun": "Gevher Hatun",
    "imaret": "İmaret", "urgan": "Urgan", "hamidiye": "Hamidiye",
    "ankara": "Ankara", "cankaya": "Çankaya", "kecioren": "Keçiören",
    "yenimahalle": "Yenimahalle", "mamak": "Mamak", "etimesgut": "Etimesgut",
    "sincan": "Sincan", "golbasi": "Gölbaşı", "altindag": "Altındağ",
    "konya": "Konya", "selcuklu": "Selçuklu", "meram": "Meram", "karatay": "Karatay"
}

def slug_guzellestir(slug):
    s = slug.strip().lower()
    if s in TR_SLUGS:
        return TR_SLUGS[s]
    return " ".join(TR_SLUGS.get(p, p.capitalize()) for p in s.split("-"))

def linkten_bilgi_cikar(link):
    # Örn: https://www.hepsiemlak.com/karaman-merkez-morcali-satilik/...
    m = re.search(r"hepsiemlak\.com/([a-z0-9-]+?)-(satilik|kiralik)", str(link).lower())
    if m:
        bolge = m.group(1).split("-")
        tur = "Kiralık" if m.group(2) == "kiralik" else "Satılık"
        il = slug_guzellestir(bolge[0]) if len(bolge) >= 1 else "Bilinmiyor"
        ilce = slug_guzellestir(bolge[1]) if len(bolge) >= 2 else "Merkez"
        mahalle = slug_guzellestir("-".join(bolge[2:])) if len(bolge) >= 3 else "Diğer"
        return il, ilce, mahalle, tur
    return None

def akilli_csv_oku(dosya_yolu):
    for enc in ["utf-8", "utf-8-sig", "cp1254", "latin1"]:
        try:
            with open(dosya_yolu, "r", encoding=enc, errors="replace") as f:
                ham_satirlar = f.read().splitlines()
            if not ham_satirlar:
                continue

            satir_listesi = []
            for satir in ham_satirlar[1:]:  # Başlık satırını atla
                s = satir.strip().rstrip(";")
                if not s:
                    continue
                if s.startswith('"') and s.endswith('"') and '""' in s:
                    s = s[1:-1].replace('""', '"')
                # Tırnak hatasından satır kaybetmemek için hücreleri doğrudan böl
                hucreler = [h.strip().strip('"') for h in re.split(r',(?=(?:[^"]*"[^"]*")*[^"]*$)|;', s)]
                if len(hucreler) <= 2:
                    hucreler = [h.strip().strip('"') for h in s.split(",")]
                satir_listesi.append(hucreler)

            if satir_listesi:
                maks_sutun = max(len(r) for r in satir_listesi)
                doldurulmus = [r + [""] * (maks_sutun - len(r)) for r in satir_listesi]
                return pd.DataFrame(doldurulmus)
        except Exception:
            continue
    return None

def csv_isle(ham_df, dosya_adi):
    dosya_kucuk = dosya_adi.lower()
    varsayilan_tur = "Kiralık" if "kiralik" in dosya_kucuk else "Satılık"
    sehir_yedek = "Karaman" if "karaman" in dosya_kucuk else ("Konya" if "konya" in dosya_kucuk else ("Ankara" if "ankara" in dosya_kucuk else "Bilinmiyor"))

    kayitlar = []
    # Sütun kayması olsa bile her satırın tüm hücrelerini tarayarak doğru değerleri yakala
    for _, row in ham_df.iterrows():
        hucreler = [str(v).strip() for v in row.values if pd.notna(v) and str(v).strip() and str(v).strip().lower() != "nan"]
        if not hucreler:
            continue

        link = ""
        fiyat = np.nan
        m2 = np.nan
        oda = "Belirtilmemiş"
        yas = "-"
        konum_metin = ""

        for h in hucreler:
            h_temiz = h.strip().strip('"')
            if not h_temiz:
                continue

            # 1. İlan linki
            if not link and ("hepsiemlak.com/" in h_temiz.lower()):
                m_url = re.search(r"(https?://[^\s\"',;]+)", h_temiz)
                if m_url:
                    link = m_url.group(1)
                    continue

            # 2. Fiyat ("2.750.000", "18.500 TL" vb.)
            if pd.isna(fiyat) and len(h_temiz) < 35 and "/" not in h_temiz:
                m_fiyat = re.fullmatch(r"(\d{1,3}(?:[.,]\d{3})+|\d{4,9})\s*(?:TL|₺)?", h_temiz, re.IGNORECASE)
                if m_fiyat:
                    val = float(m_fiyat.group(1).replace(".", "").replace(",", ""))
                    if val >= 2000:
                        fiyat = val
                        continue

            # 3. Metrekare ("145 m²", "135 m2")
            if pd.isna(m2) and len(h_temiz) < 20:
                m_m2 = re.fullmatch(r"(\d{2,4})\s*(?:m²|m2)", h_temiz, re.IGNORECASE)
                if m_m2:
                    m2 = float(m_m2.group(1))
                    continue

            # 4. Oda sayısı ("3 + 1", "2+1")
            if oda == "Belirtilmemiş" and len(h_temiz) < 20:
                m_oda = re.fullmatch(r"([1-6]\s*\+\s*[0-2]|Stüdyo)", h_temiz, re.IGNORECASE)
                if m_oda:
                    oda = m_oda.group(1).replace(" ", "")
                    continue

            # 5. Bina yaşı
            if yas == "-" and len(h_temiz) < 25 and ("yaşında" in h_temiz.lower() or "sıfır" in h_temiz.lower()):
                yas = h_temiz
                continue

            # 6. Konum metni
            if not konum_metin and "/" in h_temiz and len(h_temiz) < 60 and not h_temiz.startswith("http") and not re.search(r"\d{2}/\d{2}/\d{4}", h_temiz):
                konum_metin = h_temiz
        # Konum ve türü belirle (önce URL'den, yoksa konum metninden)
        il, ilce, mahalle, tur = sehir_yedek, "Merkez", "Diğer", varsayilan_tur
        if link:
            url_bilgi = linkten_bilgi_cikar(link)
            if url_bilgi:
                il, ilce, mahalle, tur = url_bilgi
        elif konum_metin:
            parcalar = [p.strip().title() for p in konum_metin.split("/") if p.strip()]
            if len(parcalar) >= 1 and not parcalar[0].lower().startswith("http"):
                il = parcalar[0]
            if len(parcalar) >= 2:
                ilce = parcalar[1]
            if len(parcalar) >= 3:
                mahalle = parcalar[2]

        if pd.notna(fiyat):
            if fiyat < 150000:
                tur = "Kiralık"
            elif fiyat >= 150000:
                tur = "Satılık"

        kayitlar.append({
            "il": il, "ilce": ilce, "mahalle": mahalle,
            "tur": tur, "fiyat": fiyat, "m2": m2,
            "oda": oda, "bina_yasi": yas, "ilan_linki": link
        })

    if not kayitlar:
        return pd.DataFrame()

    sonuc = pd.DataFrame(kayitlar)
    sonuc = sonuc[(sonuc["fiyat"] >= 2000) & (sonuc["fiyat"] <= 250_000_000) & (sonuc["m2"] >= 25) & (sonuc["m2"] <= 1000)].copy()
    sonuc["birim_fiyat"] = sonuc["fiyat"] / sonuc["m2"]

    satilik_gecerli = (sonuc["tur"] == "Satılık") & (sonuc["birim_fiyat"].between(2000, 500000))
    kiralik_gecerli = (sonuc["tur"] == "Kiralık") & (sonuc["birim_fiyat"].between(20, 3000))
    return sonuc[satilik_gecerli | kiralik_gecerli].copy()

def yerel_verileri_yukle():
    dosyalar = glob.glob("*.csv")
    dosyalar.sort(key=lambda x: (1 if ("test" in x.lower() or "yeni" in x.lower()) else 0, os.path.getmtime(x), x))

    tum_listeler = []
    for dosya in dosyalar:
        ham = akilli_csv_oku(dosya)
        if ham is not None and not ham.empty:
            try:
                islenmis = csv_isle(ham, dosya)
                if not islenmis.empty:
                    tum_listeler.append(islenmis)
            except Exception:
                continue

    if not tum_listeler:
        return pd.DataFrame()

    df = pd.concat(tum_listeler, ignore_index=True)

    # Mükerrer ilan temizleme ve fiyat düşüşü yakalama
    if "ilan_linki" in df.columns and "fiyat" in df.columns:
        linkli = df[df["ilan_linki"].str.startswith("http")].copy()
        linksiz = df[~df["ilan_linki"].str.startswith("http")].copy()

        if not linkli.empty:
            ilk_fiyatlar = linkli.groupby("ilan_linki")["fiyat"].first()
            linkli["eski_fiyat"] = linkli["ilan_linki"].map(ilk_fiyatlar)
            linkli = linkli.drop_duplicates(subset=["ilan_linki"], keep="last")
            linkli["Fiyat Durumu"] = linkli.apply(
                lambda r: f"🔻 Düştü (Eski: {r['eski_fiyat']:,.0f} TL)"
                if pd.notna(r["eski_fiyat"]) and r["fiyat"] < r["eski_fiyat"]
                else "Güncel",
                axis=1
            )
        if not linksiz.empty:
            ilk_fiyatlar_ls = linksiz.groupby(["il", "ilce", "mahalle", "oda", "m2"])["fiyat"].first()
            linksiz["eski_fiyat"] = linksiz.set_index(["il", "ilce", "mahalle", "oda", "m2"]).index.map(ilk_fiyatlar_ls)
            linksiz = linksiz.drop_duplicates(subset=["il", "ilce", "mahalle", "oda", "m2"], keep="last")
            linksiz["Fiyat Durumu"] = linksiz.apply(
                lambda r: f"🔻 Düştü (Eski: {r['eski_fiyat']:,.0f} TL)"
                if pd.notna(r["eski_fiyat"]) and r["fiyat"] < r["eski_fiyat"]
                else "Güncel",
                axis=1
            )

        df = pd.concat([linkli, linksiz], ignore_index=True)

    return df

df_tum = yerel_verileri_yukle()

# ---------------------------------------------------------
# 4. SOL MENÜ: BÖLGE FİLTRELERİ, ABONE & YÖNETİCİ GİRİŞİ
# ---------------------------------------------------------
with st.sidebar:
    st.subheader("Bölge Seçimi")

    if df_tum.empty:
        st.warning("Henüz CSV veri dosyası bulunamadı.")
        secili_il, secili_ilce, secili_mahalle, secili_oda, maks_butce = "Karaman", "Tüm ilçeler", "Tüm mahalleler", "Tümü", 0
    else:
        iller = sorted(df_tum["il"].dropna().unique().tolist())
        varsayilan_idx = iller.index("Karaman") if "Karaman" in iller else 0
        secili_il = st.selectbox("İl", iller, index=varsayilan_idx)

        df_il = df_tum[df_tum["il"] == secili_il]
        ilceler = ["Tüm ilçeler"] + sorted(df_il["ilce"].dropna().unique().tolist())
        secili_ilce = st.selectbox("İlçe", ilceler)

        df_ilce = df_il if secili_ilce == "Tüm ilçeler" else df_il[df_il["ilce"] == secili_ilce]
        mahalleler = ["Tüm mahalleler"] + sorted(df_ilce["mahalle"].dropna().unique().tolist())
        secili_mahalle = st.selectbox("Mahalle", mahalleler)

        odalar = ["Tümü"] + sorted(df_ilce["oda"].dropna().unique().tolist())
        secili_oda = st.selectbox("Oda Sayısı", odalar)

        maks_butce = st.number_input(
            "Maksimum Satış Bütçesi (TL)",
            min_value=0,
            value=0,
            step=250000,
            help="0 bırakırsanız tüm bütçeler listelenir."
        )

    st.markdown("---")
    st.subheader("Abone Girişi")
    if not st.session_state["abone_giris"]:
        girilen_sifre = st.text_input("Şifre", type="password", placeholder="Erişim şifresi")
        if st.button("Oturum Aç", use_container_width=True):
            if girilen_sifre == ADMIN_SIFRESI:
                st.session_state["abone_giris"] = True
                st.session_state["admin_giris"] = True
                st.rerun()
            elif girilen_sifre == ABONE_SIFRESI:
                st.session_state["abone_giris"] = True
                st.session_state["admin_giris"] = False
                st.rerun()
            else:
                st.error("Hatalı erişim şifresi.")
    else:
        rol_etiketi = "Yönetici Oturumu Aktif" if st.session_state["admin_giris"] else "Abone Oturumu Aktif"
        st.success(rol_etiketi)
        if st.button("Çıkış Yap", use_container_width=True):
            st.session_state["abone_giris"] = False
            st.session_state["admin_giris"] = False
            st.rerun()

    # SADECE ADMİN GİRİŞİ YAPILDIĞINDA GÖRÜNEN PİYASA NOTU EDİTÖRÜ
    if st.session_state.get("admin_giris", False):
        st.markdown("---")
        st.subheader("🛠️ Yönetici: Piyasa Notu")
        yeni_not = st.text_area(
            "Orta ekranda herkesin göreceği not:",
            value=st.session_state["piyasa_notu"],
            height=130
        )
        if st.button("Notu Yayınla", use_container_width=True):
            with open(NOT_DOSYASI, "w", encoding="utf-8") as f:
                f.write(yeni_not.strip())
            st.session_state["piyasa_notu"] = yeni_not.strip()
            st.success("Piyasa notu güncellendi!")
            st.rerun()

# ---------------------------------------------------------
# 5. ÖNİZLEME FİLTRELEME LİMİT KONTROLÜ
# ---------------------------------------------------------
filtre_imzasi = (secili_il, secili_ilce, secili_mahalle, secili_oda, maks_butce)
if st.session_state["son_filtre_imzasi"] is None:
    st.session_state["son_filtre_imzasi"] = filtre_imzasi
elif st.session_state["son_filtre_imzasi"] != filtre_imzasi:
    st.session_state["son_filtre_imzasi"] = filtre_imzasi
    if not st.session_state["abone_giris"]:
        st.session_state["filtre_sayaci"] += 1

kalan_hak = max(0, 2 - st.session_state["filtre_sayaci"])
kilitli = (not st.session_state["abone_giris"]) and (st.session_state["filtre_sayaci"] > 2)

# ---------------------------------------------------------
# 6. ÜST BAŞLIK VE HAFTALIK PİYASA NOTU (HERKES GÖRÜR)
# ---------------------------------------------------------
col_baslik, col_durum = st.columns([4, 1.3])
with col_baslik:
    st.markdown('<div class="ust-etiket">BÖLGESEL GAYRİMENKUL VERİ BÜLTENİ</div>', unsafe_allow_html=True)
    st.markdown('<h1 class="ana-baslik">Konut & Kira Getiri Endeksi</h1>', unsafe_allow_html=True)
    st.markdown('<div class="alt-aciklama">İlan verilerinden medyan metrekare fiyat sapmaları ve mahalle bazlı geri dönüş süreleri</div>', unsafe_allow_html=True)

with col_durum:
    if st.session_state["abone_giris"]:
        st.markdown('<div class="abone-rozet">Tam Erişim Modu • Sınırsız</div>', unsafe_allow_html=True)
    else:
        st.markdown(f'<div class="onizleme-rozet">Önizleme Modu • Kalan filtreleme hakkı: {kalan_hak}</div>', unsafe_allow_html=True)

st.subheader(f"{secili_il} — {secili_ilce}")

st.markdown(f"""
<div class="piyasa-notu-kutu">
    <div class="piyasa-notu-baslik">HAFTALIK PİYASA NOTU</div>
    <p class="piyasa-notu-metin">{st.session_state["piyasa_notu"]}</p>
</div>
""", unsafe_allow_html=True)

if kilitli:
    st.warning("Ücretsiz önizleme filtreleme hakkınız doldu. Tüm şehir, ilçe, mahalle analizleri ve ilan bağlantıları için sol menüden **Abone Girişi** yapınız.")
    st.stop()

if df_tum.empty:
    st.info("Analiz edilecek CSV dosyası bulunamadı.")
    st.stop()

# ---------------------------------------------------------
# 7. FİLTRELEME VE METRİK KARTLARI
# ---------------------------------------------------------
df_filtre = df_tum[df_tum["il"] == secili_il].copy()
if secili_ilce != "Tüm ilçeler":
    df_filtre = df_filtre[df_filtre["ilce"] == secili_ilce]
if secili_mahalle != "Tüm mahalleler":
    df_filtre = df_filtre[df_filtre["mahalle"] == secili_mahalle]
if secili_oda != "Tümü":
    df_filtre = df_filtre[df_filtre["oda"] == secili_oda]

satilik_df = df_filtre[df_filtre["tur"] == "Satılık"].copy()
kiralik_df = df_filtre[df_filtre["tur"] == "Kiralık"].copy()

if maks_butce > 0:
    satilik_df = satilik_df[satilik_df["fiyat"] <= maks_butce]

medyan_satilik_m2 = satilik_df["birim_fiyat"].median() if not satilik_df.empty else 0
medyan_aylik_kira = kiralik_df["birim_fiyat"].median() if not kiralik_df.empty else 0
medyan_aylik_kira = kiralik_df["fiyat"].median() if not kiralik_df.empty else 0
medyan_kiralik_m2 = kiralik_df["birim_fiyat"].median() if not kiralik_df.empty else 0

c1, c2, c3, c4 = st.columns(4)
with c1:
    st.markdown(f"""
    <div class="metrik-kart">
        <div class="metrik-etiket">Örneklem Hacmi</div>
        <div class="metrik-deger">{len(satilik_df) + len(kiralik_df)} İlan</div>
        <div class="metrik-alt">↑ {len(satilik_df)} satılık, {len(kiralik_df)} kiralık</div>
    </div>
    """, unsafe_allow_html=True)
with c2:
    st.markdown(f"""
    <div class="metrik-kart">
        <div class="metrik-etiket">Medyan Satılık Birim</div>
        <div class="metrik-deger">{medyan_satilik_m2:,.0f} TL/m²</div>
    </div>
    """, unsafe_allow_html=True)
with c3:
    st.markdown(f"""
    <div class="metrik-kart">
        <div class="metrik-etiket">Medyan Aylık Kira</div>
        <div class="metrik-deger">{medyan_aylik_kira:,.0f} TL</div>
    </div>
    """, unsafe_allow_html=True)
with c4:
    st.markdown(f"""
    <div class="metrik-kart">
        <div class="metrik-etiket">Medyan Kiralık Birim</div>
        <div class="metrik-deger">{medyan_kiralik_m2:,.0f} TL/m²</div>
    </div>
    """, unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

# ---------------------------------------------------------
# 8. SEKMELER (SATILIK, KİRALIK, AMORTİSMAN, HESAPLAYICI)
# ---------------------------------------------------------
sekme = st.radio(
    "Görünüm Seçin",
    ["Satılık Fırsatlar", "Kiralık Fırsatlar", "Amortisman & Getiri", "Getiri Hesaplayıcı"],
    horizontal=True,
    label_visibility="collapsed"
)
st.markdown("---")

if sekme == "Satılık Fırsatlar":
    st.subheader(f"{secili_il} Satılık Konut Analizi")
    if satilik_df.empty or medyan_satilik_m2 <= 0:
        st.info("Seçili kriterlerde satılık ilan bulunamadı.")
    else:
        satilik_df["Sapma (%)"] = ((satilik_df["birim_fiyat"] - medyan_satilik_m2) / medyan_satilik_m2) * 100
        
        gorunum_modu = st.radio(
            "Listeleme Kapsamı",
            ["Sadece Medyan Altı Fırsatlar", f"Tüm Satılık İlanlar ({len(satilik_df)} İlan)"],
            horizontal=True,
            key="satilik_kapsam"
        )
        
        if gorunum_modu == "Sadece Medyan Altı Fırsatlar":
            gosterilecek = satilik_df[satilik_df["Sapma (%)"] <= 0].sort_values("Sapma (%)")
        else:
            gosterilecek = satilik_df.sort_values("Sapma (%)")

        tablo = pd.DataFrame({
            "İlçe": gosterilecek["ilce"],
            "Mahalle": gosterilecek["mahalle"],
            "Oda": gosterilecek["oda"],
            "Brüt m²": gosterilecek["m2"].map(lambda x: f"{x:,.0f}"),
            "Fiyat": gosterilecek["fiyat"].map(lambda x: f"{x:,.0f} TL"),
            "Birim Fiyat": gosterilecek["birim_fiyat"].map(lambda x: f"{x:,.0f} TL/m²"),
            "Sapma (%)": gosterilecek["Sapma (%)"].map(lambda x: f"%{x:.1f}"),
            "Durum": gosterilecek.get("Fiyat Durumu", "Güncel"),
            "Bina Yaşı": gosterilecek["bina_yasi"],
            "İlan Bağlantısı": gosterilecek["ilan_linki"] if st.session_state["abone_giris"] else "🔒 Abone Girişi Gerekli"
        })

        if st.session_state["abone_giris"]:
            st.caption(f"Toplam **{len(tablo)}** ilan listeleniyor.")
            st.dataframe(
                tablo,
                use_container_width=True,
                hide_index=True,
                height=520,
                column_config={"İlan Bağlantısı": st.column_config.LinkColumn("İlan Bağlantısı", display_text="İlanı Görüntüle")}
            )
        else:
            st.dataframe(tablo.head(10), use_container_width=True, hide_index=True)
            if len(tablo) > 10:
                st.info(f"Önizleme modunda ilk 10 ilan gösterilmektedir. Kalan {len(tablo) - 10} ilanı ve doğrudan ilan bağlantılarını görmek için sol menüden abone şifresiyle giriş yapınız.")
elif sekme == "Kiralık Fırsatlar":
    st.subheader(f"{secili_il} Kiralık Konut Analizi")
    if kiralik_df.empty or medyan_kiralik_m2 <= 0:
        st.info("Seçili kriterlerde kiralık ilan bulunamadı.")
    else:
        kiralik_df["Sapma (%)"] = ((kiralik_df["birim_fiyat"] - medyan_kiralik_m2) / medyan_kiralik_m2) * 100
        
        gorunum_modu_k = st.radio(
            "Listeleme Kapsamı",
            ["Sadece Medyan Altı Fırsatlar", f"Tüm Kiralık İlanlar ({len(kiralik_df)} İlan)"],
            horizontal=True,
            key="kiralik_kapsam"
        )
        
        if gorunum_modu_k == "Sadece Medyan Altı Fırsatlar":
            gosterilecek = kiralik_df[kiralik_df["Sapma (%)"] <= 0].sort_values("Sapma (%)")
        else:
            gosterilecek = kiralik_df.sort_values("Sapma (%)")

        tablo = pd.DataFrame({
            "İlçe": gosterilecek["ilce"],
            "Mahalle": gosterilecek["mahalle"],
            "Oda": gosterilecek["oda"],
            "Brüt m²": gosterilecek["m2"].map(lambda x: f"{x:,.0f}"),
            "Aylık Kira": gosterilecek["fiyat"].map(lambda x: f"{x:,.0f} TL"),
            "Birim Kira": gosterilecek["birim_fiyat"].map(lambda x: f"{x:,.0f} TL/m²"),
            "Sapma (%)": gosterilecek["Sapma (%)"].map(lambda x: f"%{x:.1f}"),
            "Durum": gosterilecek.get("Fiyat Durumu", "Güncel"),
            "İlan Bağlantısı": gosterilecek["ilan_linki"] if st.session_state["abone_giris"] else "🔒 Abone Girişi Gerekli"
        })

        if st.session_state["abone_giris"]:
            st.caption(f"Toplam **{len(tablo)}** ilan listeleniyor.")
            st.dataframe(
                tablo,
                use_container_width=True,
                hide_index=True,
                height=520,
                column_config={"İlan Bağlantısı": st.column_config.LinkColumn("İlan Bağlantısı", display_text="İlanı Görüntüle")}
            )
        else:
            st.dataframe(tablo.head(10), use_container_width=True, hide_index=True)
            if len(tablo) > 10:
                st.info(f"Önizleme modunda ilk 10 ilan gösterilmektedir. Kalan {len(tablo) - 10} ilanı ve doğrudan ilan bağlantılarını görmek için sol menüden abone şifresiyle giriş yapınız.")

elif sekme == "Amortisman & Getiri":
    st.subheader("Mahalle Bazlı Geri Dönüş (Amortisman) Süreleri")
    if satilik_df.empty or kiralik_df.empty:
        st.info("Amortisman hesabı için hem satılık hem kiralık ilan verisi gereklidir.")
    else:
        s_mah = satilik_df.groupby(["ilce", "mahalle"])["birim_fiyat"].median().reset_index().rename(columns={"birim_fiyat": "satilik_m2"})
        k_mah = kiralik_df.groupby(["ilce", "mahalle"])["birim_fiyat"].median().reset_index().rename(columns={"birim_fiyat": "kiralik_m2"})
        birlesik = pd.merge(s_mah, k_mah, on=["ilce", "mahalle"])

        if birlesik.empty:
            st.info("Aynı mahallede hem satılık hem kiralık eşleşmesi bulunamadı.")
        else:
            birlesik["Amortisman (Yıl)"] = (birlesik["satilik_m2"] / (birlesik["kiralik_m2"] * 12)).round(1)
            birlesik["Brüt Getiri (%)"] = (((birlesik["kiralik_m2"] * 12) / birlesik["satilik_m2"]) * 100).round(2)
            birlesik = birlesik.sort_values("Amortisman (Yıl)")

            st.dataframe(
                pd.DataFrame({
                    "İlçe": birlesik["ilce"],
                    "Mahalle": birlesik["mahalle"],
                    "Satılık Birim": birlesik["satilik_m2"].map(lambda x: f"{x:,.0f} TL/m²"),
                    "Kiralık Birim": birlesik["kiralik_m2"].map(lambda x: f"{x:,.0f} TL/m²"),
                    "Amortisman (Yıl)": birlesik["Amortisman (Yıl)"],
                    "Yıllık Brüt Getiri": birlesik["Brüt Getiri (%)"].map(lambda x: f"%{x:.2f}")
                }),
                use_container_width=True,
                hide_index=True
            )

elif sekme == "Getiri Hesaplayıcı":
    st.subheader("Yatırım & Amortisman Simülatörü")
    hc1, hc2, hc3 = st.columns(3)
    with hc1:
        alis_fiyati = st.number_input("Konut Satın Alma Fiyatı (TL)", min_value=100000, value=3000000, step=100000)
    with hc2:
        tadilat_maliyeti = st.number_input("Tadilat & Tapu Masrafı (TL)", min_value=0, value=150000, step=25000)
    with hc3:
        beklenen_kira = st.number_input("Beklenen Aylık Kira (TL)", min_value=1000, value=18500, step=500)

    toplam_yatirim = alis_fiyati + tadilat_maliyeti
    yillik_kira = beklenen_kira * 12
    amortisman_yil = toplam_yatirim / yillik_kira if yillik_kira > 0 else 0
    yillik_getiri = (yillik_kira / toplam_yatirim) * 100 if toplam_yatirim > 0 else 0

    m1, m2, m3 = st.columns(3)
    m1.metric("Toplam Yatırım Maliyeti", f"{toplam_yatirim:,.0f} TL")
    m2.metric("Geri Dönüş Süresi", f"{amortisman_yil:.1f} Yıl")
    m3.metric("Yıllık Brüt Kira Getirisi", f"%{yillik_getiri:.2f}")

# Alt bilgi çubuğu
guncelleme_zamani = datetime.now().strftime("%d.%m.%Y %H:%M")
st.markdown(f'<div class="subtle-footer">Veri Güncelleme: {guncelleme_zamani}</div>', unsafe_allow_html=True)
