import glob
import json
import os
import re
import urllib.request
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
import streamlit as st

# ---------------------------------------------------------
# 1. SAYFA VE GÜVENLİK AYARLARI
# ---------------------------------------------------------
st.set_page_config(
    page_title="Konut & Kira Getiri Endeksi",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

def gizli_ayar_oku(anahtar, varsayilan):
    try:
        return st.secrets.get(anahtar, varsayilan)
    except Exception:
        return varsayilan


ABONE_SIFRESI = gizli_ayar_oku("ABONE_SIFRESI", "")
ADMIN_SIFRESI = gizli_ayar_oku("ADMIN_SIFRESI", "")
TELEGRAM_BOT_TOKEN = gizli_ayar_oku("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = gizli_ayar_oku("TELEGRAM_CHAT_ID", "")


def ofis_sifrelerini_yukle():
    """Ofis şifrelerini yalnızca güvenli Streamlit Secrets üzerinden okur."""
    sifreler = {}
    if ABONE_SIFRESI:
        sifreler[ABONE_SIFRESI] = "Genel Abone"
    ham = gizli_ayar_oku("OFIS_SIFRELERI", None)
    if ham:
        try:
            if isinstance(ham, str):
                ham = json.loads(ham)
            for k, v in dict(ham).items():
                if k and v:
                    sifreler[str(k)] = str(v)
        except Exception:
            pass
    return sifreler


OFIS_SIFRELERI = ofis_sifrelerini_yukle()

REF_ISIMLERI = {
    "emin": "Emin Emlak",
    "deniz": "Deniz Emlak",
    "karademir": "Karademir Emlak",
    "efe": "Efe Emlak",
    "doruk": "Doruk Gayrimenkul",
    "unal": "Ünal Yapı Emlak",
    "ugur": "Uğur Emlak",
}


@st.cache_resource
def ziyaret_kayit_deposu():
    return []


def tr_simdi():
    return datetime.now(timezone(timedelta(hours=3))).strftime("%d.%m.%Y %H:%M:%S")


def telegram_bildir(mesaj):
    """Telegram Bot API üzerinden ücretsiz anlık bildirim gönderir."""
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        return
    try:
        url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
        veri = json.dumps({"chat_id": str(TELEGRAM_CHAT_ID), "text": mesaj}).encode("utf-8")
        istek = urllib.request.Request(url, data=veri, headers={"Content-Type": "application/json"})
        urllib.request.urlopen(istek, timeout=3)
    except Exception:
        pass


def ziyaret_kaydet(kimlik, eylem, bildirim_gonder=True):
    """Ziyareti sunucu belleğine ekler ve istenirse Telegram bildirimi atar."""
    zaman = tr_simdi()
    depo = ziyaret_kayit_deposu()
    depo.insert(0, {"Zaman (TSİ)": zaman, "Ofis / Ziyaretçi": kimlik, "İşlem": eylem})
    if len(depo) > 100:
        del depo[100:]
    if bildirim_gonder:
        telegram_bildir(f"📊 Emlak Endeksi\n👤 {kimlik}\n📌 {eylem}\n🕒 {zaman}")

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
if "son_sekme" not in st.session_state:
    st.session_state["son_sekme"] = None
if "piyasa_notu" not in st.session_state:
    st.session_state["piyasa_notu"] = piyasa_notunu_oku()
if "ofis_adi" not in st.session_state:
    ref_param = str(st.query_params.get("ref", "")).strip().lower()
    if ref_param:
        st.session_state["ofis_adi"] = REF_ISIMLERI.get(ref_param, ref_param.title())
    else:
        st.session_state["ofis_adi"] = "Misafir Ziyaretçi"
if "ref_bildirildi" not in st.session_state:
    st.session_state["ref_bildirildi"] = False

if not st.session_state["ref_bildirildi"]:
    ref_param = str(st.query_params.get("ref", "")).strip()
    if ref_param:
        st.session_state["ref_bildirildi"] = True
        ziyaret_kaydet(st.session_state["ofis_adi"], f"Özel link (?ref={ref_param}) ile siteyi açtı")

# ---------------------------------------------------------
# 2. TASTE-SKILL SWISS-EDİTORYAL MİMARİ TASARIM SİSTEMİ
# ---------------------------------------------------------
st.markdown(
    """
<style>
    @import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600;700&family=Space+Grotesk:wght@500;600;700&family=Syne:wght@700;800&display=swap');

    :root {
        --paper: #f4f1ea;
        --paper-alt: #ebe6dc;
        --surface: #ffffff;
        --ink: #141413;
        --ink-muted: #57534e;
        --accent-lime: #d9f99d;
        --accent-volt: #c8f135;
        --accent-blue: #1d4ed8;
        --accent-rose: #ffe4e6;
        --accent-mint: #d1fae5;
        --accent-sky: #dbeafe;
    }

    html, body, [class*="css"] {
        font-family: 'Space Grotesk', -apple-system, BlinkMacSystemFont, sans-serif;
        color: var(--ink);
    }

    /* Streamlit dark-theme widget override (tam kontrast) */
    .stApp, [data-testid="stAppViewContainer"] {
        --background-color: #f4f1ea;
        --secondary-background-color: #ebe6dc;
        --text-color: #141413;
        background-color: var(--paper) !important;
        color: var(--ink) !important;
    }

    header[data-testid="stHeader"] {
        background-color: transparent !important;
        color: var(--ink) !important;
    }

    header[data-testid="stHeader"] svg,
    [data-testid="stSidebarCollapseButton"] svg,
    [data-testid="stExpandSidebarButton"] svg,
    [data-testid="collapsedControl"] svg {
        color: var(--ink) !important;
        fill: var(--ink) !important;
    }

    [data-testid="stWidgetLabel"] p,
    [data-testid="stWidgetLabel"] label,
    .stRadio > label,
    .stSelectbox > label,
    .stNumberInput > label,
    .stTextInput > label {
        color: var(--ink) !important;
        font-weight: 600 !important;
    }

    [data-baseweb="select"] > div,
    [data-baseweb="select"] > div > div,
    [data-baseweb="input"],
    [data-baseweb="input"] > div,
    [data-baseweb="base-input"],
    [data-baseweb="base-input"] > div {
        background-color: #ffffff !important;
        color: var(--ink) !important;
        border-color: var(--ink) !important;
        border-radius: 0px !important;
    }

    [data-baseweb="select"] > div,
    [data-baseweb="input"] {
        border: 1.5px solid var(--ink) !important;
    }

    [data-baseweb="select"] span,
    [data-baseweb="select"] svg,
    [data-baseweb="input"] input,
    [data-baseweb="base-input"] input,
    textarea {
        background-color: #ffffff !important;
        color: var(--ink) !important;
        -webkit-text-fill-color: var(--ink) !important;
        fill: var(--ink) !important;
    }

    div[data-testid="stNumberInput"] button {
        background-color: var(--paper-alt) !important;
        color: var(--ink) !important;
        border: 1px solid var(--ink) !important;
    }

    div[data-testid="stNumberInput"] button svg {
        fill: var(--ink) !important;
        color: var(--ink) !important;
    }

    section[data-testid="stSidebar"] button[kind="primary"] {
        background-color: var(--ink) !important;
        color: var(--paper) !important;
        border: 1.5px solid var(--ink) !important;
        border-radius: 0px !important;
    }

    section[data-testid="stSidebar"] button[kind="primary"] * {
        color: var(--paper) !important;
    }

    div[data-testid="stAlert"],
    div[data-testid="stAlert"] > div {
        background-color: var(--accent-sky) !important;
        color: var(--ink) !important;
        border: 1.5px solid var(--ink) !important;
        border-radius: 0px !important;
    }

    div[data-testid="stAlert"] > div {
        border: none !important;
    }

    div[data-testid="stAlert"] * {
        color: var(--ink) !important;
    }

    div[data-testid="stMetric"] {
        background-color: var(--surface) !important;
        border: 1.5px solid var(--ink) !important;
        box-shadow: 4px 4px 0px var(--ink) !important;
        padding: 1rem 1.15rem !important;
    }

    div[data-testid="stMetricLabel"] *,
    div[data-testid="stMetricValue"] * {
        color: var(--ink) !important;
    }

    .block-container {
        max-width: 1340px;
        padding-top: 2.6rem;
        padding-bottom: 4.5rem;
    }

    @keyframes heroEnter {
        from { opacity: 0; transform: translateY(10px); }
        to { opacity: 1; transform: translateY(0); }
    }

    /* Üst Swiss-Grid Hero Masthead */
    .swiss-hero {
        display: grid;
        grid-template-columns: 1.65fr 1fr;
        border: 1.5px solid var(--ink);
        background-color: var(--surface);
        margin-bottom: 1.5rem;
        animation: heroEnter 0.45s cubic-bezier(0.16, 1, 0.3, 1) forwards;
    }

    @media (max-width: 900px) {
        .swiss-hero {
            grid-template-columns: 1fr;
        }
    }

    .swiss-hero-left {
        padding: 1.6rem 1.8rem;
        border-right: 1.5px solid var(--ink);
        background-image:
            linear-gradient(to right, rgba(20, 20, 19, 0.045) 1px, transparent 1px),
            linear-gradient(to bottom, rgba(20, 20, 19, 0.045) 1px, transparent 1px);
        background-size: 28px 28px;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
        gap: 0.9rem;
    }

    .swiss-kicker-row {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 0.75rem;
        flex-wrap: wrap;
    }

    .ust-etiket {
        font-family: 'IBM Plex Mono', monospace;
        font-size: 0.74rem;
        font-weight: 700;
        letter-spacing: 0.08em;
        text-transform: uppercase;
        background-color: var(--ink);
        color: var(--paper);
        padding: 3px 9px;
        display: inline-block;
    }

    .ana-baslik {
        font-family: 'Syne', 'Space Grotesk', sans-serif;
        font-size: clamp(2rem, 3.2vw, 3rem);
        font-weight: 800;
        letter-spacing: -0.035em;
        text-transform: uppercase;
        color: var(--ink);
        margin: 0;
        line-height: 0.98;
    }

    .alt-aciklama {
        color: var(--ink-muted);
        font-size: 0.95rem;
        line-height: 1.45;
        margin: 0;
        max-width: 560px;
    }

    /* Sağ Dosya / Durum Paneli */
    .swiss-hero-right {
        display: flex;
        flex-direction: column;
    }

    .dossier-band {
        padding: 0.85rem 1.2rem;
        border-bottom: 1.5px solid var(--ink);
        display: flex;
        justify-content: space-between;
        align-items: center;
        gap: 0.75rem;
        transition: background-color 160ms ease;
    }

    .dossier-band:last-child {
        border-bottom: none;
        flex: 1;
    }

    .dossier-band.volt {
        background-color: var(--accent-volt);
    }

    .dossier-band.dark {
        background-color: var(--ink);
        color: var(--paper);
    }

    .dossier-band.paper-alt {
        background-color: var(--paper-alt);
    }

    .dossier-label {
        font-family: 'IBM Plex Mono', monospace;
        font-size: 0.72rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.06em;
    }

    .dossier-val {
        font-family: 'IBM Plex Mono', monospace;
        font-size: 1rem;
        font-weight: 700;
    }

    .onizleme-rozet, .abone-rozet {
        font-family: 'IBM Plex Mono', monospace;
        font-size: 0.74rem;
        font-weight: 700;
        padding: 3px 9px;
        border: 1.5px solid var(--ink);
        text-transform: uppercase;
    }

    .onizleme-rozet {
        background-color: var(--accent-volt);
        color: var(--ink);
    }

    .abone-rozet {
        background-color: var(--accent-mint);
        color: var(--ink);
    }

    /* Bölge & Piyasa Notu Bloğu */
    .bolge-baslik-bar {
        display: flex;
        align-items: center;
        justify-content: space-between;
        border-bottom: 1.5px solid var(--ink);
        padding-bottom: 0.55rem;
        margin-bottom: 0.9rem;
    }

    .bolge-baslik {
        font-family: 'Syne', 'Space Grotesk', sans-serif;
        font-size: 1.35rem;
        font-weight: 800;
        text-transform: uppercase;
        letter-spacing: -0.02em;
        color: var(--ink);
        margin: 0;
    }

    .bolge-meta {
        font-family: 'IBM Plex Mono', monospace;
        font-size: 0.78rem;
        font-weight: 600;
        color: var(--ink);
        background-color: var(--paper-alt);
        border: 1px solid var(--ink);
        padding: 3px 8px;
    }

    .piyasa-notu-kutu {
        background-color: var(--surface);
        border: 1.5px solid var(--ink);
        box-shadow: 4px 4px 0px var(--ink);
        padding: 0.95rem 1.2rem;
        margin-bottom: 1.65rem;
    }

    .piyasa-notu-baslik {
        font-family: 'IBM Plex Mono', monospace;
        color: var(--accent-blue);
        font-size: 0.72rem;
        font-weight: 700;
        letter-spacing: 0.08em;
        text-transform: uppercase;
        margin-bottom: 0.3rem;
    }

    .piyasa-notu-metin {
        color: var(--ink);
        font-size: 0.94rem;
        line-height: 1.5;
        margin: 0;
    }

    /* Dossier Index-Tab KPI Kartları */
    .metrik-wrap {
        position: relative;
        margin-top: 0.85rem;
    }

    .metrik-tab {
        display: inline-block;
        font-family: 'IBM Plex Mono', monospace;
        font-size: 0.7rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.06em;
        padding: 3px 10px;
        border: 1.5px solid var(--ink);
        border-bottom: none;
        background-color: var(--surface);
        color: var(--ink);
    }

    .metrik-kart {
        border: 1.5px solid var(--ink);
        padding: 1.05rem 1.1rem;
        min-height: 118px;
        box-shadow: 4px 4px 0px var(--ink);
        transition: transform 160ms ease, box-shadow 160ms ease;
    }

    .metrik-kart:hover {
        transform: translate(-2px, -2px);
        box-shadow: 6px 6px 0px var(--ink);
    }

    .metrik-kart.c-mint, .metrik-tab.c-mint { background-color: var(--accent-mint); }
    .metrik-kart.c-sky, .metrik-tab.c-sky { background-color: var(--accent-sky); }
    .metrik-kart.c-volt, .metrik-tab.c-volt { background-color: var(--accent-volt); }
    .metrik-kart.c-rose, .metrik-tab.c-rose { background-color: var(--accent-rose); }

    .metrik-etiket {
        color: var(--ink);
        font-size: 0.78rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.04em;
        margin-bottom: 0.35rem;
    }

    .metrik-deger {
        font-family: 'IBM Plex Mono', monospace;
        font-variant-numeric: tabular-nums;
        font-size: 1.6rem;
        font-weight: 700;
        letter-spacing: -0.03em;
        color: var(--ink);
        margin-bottom: 0.35rem;
    }

    .metrik-alt {
        font-family: 'IBM Plex Mono', monospace;
        background-color: var(--ink);
        color: var(--paper);
        font-size: 0.72rem;
        font-weight: 600;
        padding: 2px 7px;
        display: inline-block;
    }

    /* Sekme Çubuğu & Kontroller */
    div[role="radiogroup"] {
        background-color: var(--surface);
        border: 1.5px solid var(--ink);
        padding: 4px;
        gap: 6px;
    }

    div[role="radiogroup"] label {
        color: var(--ink) !important;
        font-weight: 600 !important;
    }

    section[data-testid="stSidebar"] {
        background-color: var(--paper-alt);
        border-right: 1.5px solid var(--ink);
    }

    section[data-testid="stSidebar"] * {
        color: var(--ink);
    }

    div[data-testid="stDataFrame"] {
        border: 1.5px solid var(--ink);
        box-shadow: 4px 4px 0px var(--ink);
    }

    .subtle-footer {
        position: fixed;
        bottom: 12px;
        right: 16px;
        background-color: var(--ink);
        color: var(--paper);
        border: 1.5px solid var(--ink);
        padding: 4px 10px;
        font-family: 'IBM Plex Mono', monospace;
        font-size: 0.72rem;
        z-index: 999;
        pointer-events: none;
    }
</style>
""",
    unsafe_allow_html=True,
)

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
    "konya": "Konya", "selcuklu": "Selçuklu", "meram": "Meram", "karatay": "Karatay",
}


def slug_guzellestir(slug):
    s = slug.strip().lower()
    if s in TR_SLUGS:
        return TR_SLUGS[s]
    return " ".join(TR_SLUGS.get(p, p.capitalize()) for p in s.split("-"))


def linkten_bilgi_cikar(link):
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
            for satir in ham_satirlar[1:]:
                s = satir.strip().rstrip(";")
                if not s:
                    continue
                if s.startswith('"') and s.endswith('"') and '""' in s:
                    s = s[1:-1].replace('""', '"')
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
    sehir_yedek = (
        "Karaman"
        if "karaman" in dosya_kucuk
        else ("Konya" if "konya" in dosya_kucuk else ("Ankara" if "ankara" in dosya_kucuk else "Bilinmiyor"))
    )

    kayitlar = []
    for _, row in ham_df.iterrows():
        hucreler = [
            str(v).strip()
            for v in row.values
            if pd.notna(v) and str(v).strip() and str(v).strip().lower() != "nan"
        ]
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

            if not link and ("hepsiemlak.com/" in h_temiz.lower()):
                m_url = re.search(r"(https?://[^\s\"',;]+)", h_temiz)
                if m_url:
                    link = m_url.group(1)
                    continue

            if pd.isna(fiyat) and len(h_temiz) < 35 and "/" not in h_temiz:
                m_fiyat = re.fullmatch(r"(\d{1,3}(?:[.,]\d{3})+|\d{4,9})\s*(?:TL|₺)?", h_temiz, re.IGNORECASE)
                if m_fiyat:
                    val = float(m_fiyat.group(1).replace(".", "").replace(",", ""))
                    if val >= 2000:
                        fiyat = val
                        continue

            if pd.isna(m2) and len(h_temiz) < 20:
                m_m2 = re.fullmatch(r"(\d{2,4})\s*(?:m²|m2)", h_temiz, re.IGNORECASE)
                if m_m2:
                    m2 = float(m_m2.group(1))
                    continue

            if oda == "Belirtilmemiş" and len(h_temiz) < 20:
                m_oda = re.fullmatch(r"([1-6]\s*\+\s*[0-2]|Stüdyo)", h_temiz, re.IGNORECASE)
                if m_oda:
                    oda = m_oda.group(1).replace(" ", "")
                    continue

            if yas == "-" and len(h_temiz) < 25 and ("yaşında" in h_temiz.lower() or "sıfır" in h_temiz.lower()):
                yas = h_temiz
                continue

            if (
                not konum_metin
                and "/" in h_temiz
                and len(h_temiz) < 60
                and not h_temiz.startswith("http")
                and not re.search(r"\d{2}/\d{2}/\d{4}", h_temiz)
            ):
                konum_metin = h_temiz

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

        kayitlar.append(
            {
                "il": il, "ilce": ilce, "mahalle": mahalle,
                "tur": tur, "fiyat": fiyat, "m2": m2,
                "oda": oda, "bina_yasi": yas, "ilan_linki": link,
            }
        )

    if not kayitlar:
        return pd.DataFrame()

    sonuc = pd.DataFrame(kayitlar)
    sonuc = sonuc[
        (sonuc["fiyat"] >= 2000)
        & (sonuc["fiyat"] <= 250_000_000)
        & (sonuc["m2"] >= 25)
        & (sonuc["m2"] <= 1000)
    ].copy()
    sonuc["birim_fiyat"] = sonuc["fiyat"] / sonuc["m2"]

    satilik_gecerli = (sonuc["tur"] == "Satılık") & (sonuc["birim_fiyat"].between(2000, 500000))
    kiralik_gecerli = (sonuc["tur"] == "Kiralık") & (sonuc["birim_fiyat"].between(20, 3000))
    return sonuc[satilik_gecerli | kiralik_gecerli].copy()


@st.cache_data(ttl=300)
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
                axis=1,
            )
        if not linksiz.empty:
            ilk_fiyatlar_ls = linksiz.groupby(["il", "ilce", "mahalle", "oda", "m2"])["fiyat"].first()
            linksiz["eski_fiyat"] = linksiz.set_index(["il", "ilce", "mahalle", "oda", "m2"]).index.map(
                ilk_fiyatlar_ls
            )
            linksiz = linksiz.drop_duplicates(subset=["il", "ilce", "mahalle", "oda", "m2"], keep="last")
            linksiz["Fiyat Durumu"] = linksiz.apply(
                lambda r: f"🔻 Düştü (Eski: {r['eski_fiyat']:,.0f} TL)"
                if pd.notna(r["eski_fiyat"]) and r["fiyat"] < r["eski_fiyat"]
                else "Güncel",
                axis=1,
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
        secili_il, secili_ilce, secili_mahalle, secili_oda, maks_butce = (
            "Karaman", "Tüm ilçeler", "Tüm mahalleler", "Tümü", 0
        )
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
            help="0 bırakırsanız tüm bütçeler listelenir.",
        )

    st.markdown("---")
    st.subheader("Abone Girişi")
    if not st.session_state["abone_giris"]:
        girilen_sifre = st.text_input("Şifre", type="password", placeholder="Erişim şifresi")
        if st.button("Oturum Aç", use_container_width=True, type="primary"):
            if ADMIN_SIFRESI and girilen_sifre == ADMIN_SIFRESI:
                st.session_state["abone_giris"] = True
                st.session_state["admin_giris"] = True
                st.session_state["ofis_adi"] = "Yönetici"
                st.rerun()
            elif girilen_sifre and girilen_sifre in OFIS_SIFRELERI:
                st.session_state["abone_giris"] = True
                st.session_state["admin_giris"] = False
                ofis_etiketi = OFIS_SIFRELERI[girilen_sifre]
                if st.session_state["ofis_adi"] != "Misafir Ziyaretçi" and girilen_sifre == ABONE_SIFRESI:
                    ofis_etiketi = f"{st.session_state['ofis_adi']} ({ABONE_SIFRESI})"
                st.session_state["ofis_adi"] = ofis_etiketi
                ziyaret_kaydet(ofis_etiketi, f"Şifre ile tam erişim açtı (İl: {secili_il})")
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

    if st.session_state.get("admin_giris", False):
        st.markdown("---")
        st.subheader("Yönetici: Piyasa Notu")
        yeni_not = st.text_area(
            "Orta ekranda herkesin göreceği not:",
            value=st.session_state["piyasa_notu"],
            height=130,
        )
        if st.button("Notu Yayınla", use_container_width=True):
            with open(NOT_DOSYASI, "w", encoding="utf-8") as f:
                f.write(yeni_not.strip())
            st.session_state["piyasa_notu"] = yeni_not.strip()
            st.success("Piyasa notu güncellendi!")
            st.rerun()

        with st.expander("Son Ziyaretçiler", expanded=False):
            kayitlar = ziyaret_kayit_deposu()
            if kayitlar:
                st.dataframe(pd.DataFrame(kayitlar), use_container_width=True, hide_index=True)
            else:
                st.caption("Henüz etkileşim kaydı yok.")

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
    if not st.session_state["admin_giris"]:
        ziyaret_kaydet(
            st.session_state["ofis_adi"],
            f"Filtre değiştirdi: {secili_il} / {secili_ilce} / {secili_mahalle}",
        )

kalan_hak = max(0, 2 - st.session_state["filtre_sayaci"])
kilitli = (not st.session_state["abone_giris"]) and (st.session_state["filtre_sayaci"] > 2)

# ---------------------------------------------------------
# 6. ÜST SWISS-GRID HERO VE HAFTALIK PİYASA NOTU
# ---------------------------------------------------------
if st.session_state["abone_giris"]:
    rozet_html = '<span class="abone-rozet">Tam Erişim · Sınırsız</span>'
else:
    rozet_html = f'<span class="onizleme-rozet">Önizleme · {kalan_hak} hak</span>'

st.markdown(
    f"""
<div class="swiss-hero">
    <div class="swiss-hero-left">
        <div class="swiss-kicker-row">
            <span class="ust-etiket">Bölgesel Gayrimenkul Veri Bülteni</span>
            {rozet_html}
        </div>
        <h1 class="ana-baslik">Konut &amp; Kira<br>Getiri Endeksi</h1>
        <p class="alt-aciklama">İlan verilerinden medyan metrekare fiyat sapmaları, fiyat düşüşü radarı ve mahalle bazlı geri dönüş süreleri.</p>
    </div>
    <div class="swiss-hero-right">
        <div class="dossier-band volt">
            <span class="dossier-label">Aktif Bölge</span>
            <span class="dossier-val">{secili_il} / {secili_ilce}</span>
        </div>
        <div class="dossier-band paper-alt">
            <span class="dossier-label">Tekil Veri Havuzu</span>
            <span class="dossier-val">{len(df_tum)} İlan</span>
        </div>
        <div class="dossier-band dark">
            <span class="dossier-label">Birim / Hedef</span>
            <span class="dossier-val">TL/m² · Amortisman</span>
        </div>
    </div>
</div>
""",
    unsafe_allow_html=True,
)

if kilitli:
    st.warning(
        "Ücretsiz önizleme filtreleme hakkınız doldu. Tüm şehir, ilçe, mahalle analizleri ve ilan bağlantıları için sol menüden **Abone Girişi** yapınız."
    )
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
medyan_aylik_kira = kiralik_df["fiyat"].median() if not kiralik_df.empty else 0
medyan_kiralik_m2 = kiralik_df["birim_fiyat"].median() if not kiralik_df.empty else 0

st.markdown(
    f"""
<div class="bolge-baslik-bar">
    <h2 class="bolge-baslik">{secili_il} — {secili_ilce}</h2>
    <span class="bolge-meta">{len(satilik_df) + len(kiralik_df)} filtrelenmiş ilan</span>
</div>
<div class="piyasa-notu-kutu">
    <div class="piyasa-notu-baslik">Haftalık Piyasa Notu</div>
    <p class="piyasa-notu-metin">{st.session_state["piyasa_notu"]}</p>
</div>
""",
    unsafe_allow_html=True,
)

c1, c2, c3, c4 = st.columns(4)
with c1:
    st.markdown(
        f"""
    <div class="metrik-wrap">
        <span class="metrik-tab c-mint">01 / Örneklem</span>
        <div class="metrik-kart c-mint">
            <div class="metrik-etiket">Örneklem Hacmi</div>
            <div class="metrik-deger">{len(satilik_df) + len(kiralik_df)} İlan</div>
            <div class="metrik-alt">{len(satilik_df)} satılık · {len(kiralik_df)} kiralık</div>
        </div>
    </div>
    """,
        unsafe_allow_html=True,
    )
with c2:
    st.markdown(
        f"""
    <div class="metrik-wrap">
        <span class="metrik-tab c-volt">02 / Satılık</span>
        <div class="metrik-kart c-volt">
            <div class="metrik-etiket">Medyan Satılık Birim</div>
            <div class="metrik-deger">{medyan_satilik_m2:,.0f} TL/m²</div>
        </div>
    </div>
    """,
        unsafe_allow_html=True,
    )
with c3:
    st.markdown(
        f"""
    <div class="metrik-wrap">
        <span class="metrik-tab c-sky">03 / Kira</span>
        <div class="metrik-kart c-sky">
            <div class="metrik-etiket">Medyan Aylık Kira</div>
            <div class="metrik-deger">{medyan_aylik_kira:,.0f} TL</div>
        </div>
    </div>
    """,
        unsafe_allow_html=True,
    )
with c4:
    st.markdown(
        f"""
    <div class="metrik-wrap">
        <span class="metrik-tab c-rose">04 / Birim Kira</span>
        <div class="metrik-kart c-rose">
            <div class="metrik-etiket">Medyan Kiralık Birim</div>
            <div class="metrik-deger">{medyan_kiralik_m2:,.0f} TL/m²</div>
        </div>
    </div>
    """,
        unsafe_allow_html=True,
    )

st.markdown("<br>", unsafe_allow_html=True)

# ---------------------------------------------------------
# 8. SEKMELER (SATILIK, KİRALIK, AMORTİSMAN, HESAPLAYICI)
# ---------------------------------------------------------
sekme = st.radio(
    "Görünüm Seçin",
    ["Satılık Fırsatlar", "Kiralık Fırsatlar", "Amortisman & Getiri", "Getiri Hesaplayıcı"],
    horizontal=True,
    label_visibility="collapsed",
)
if st.session_state["son_sekme"] is None:
    st.session_state["son_sekme"] = sekme
elif st.session_state["son_sekme"] != sekme:
    st.session_state["son_sekme"] = sekme
    if not st.session_state["admin_giris"]:
        ziyaret_kaydet(st.session_state["ofis_adi"], f"Sekme açtı: {sekme} ({secili_il})")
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
            key="satilik_kapsam",
        )

        if gorunum_modu == "Sadece Medyan Altı Fırsatlar":
            gosterilecek = satilik_df[satilik_df["Sapma (%)"] <= 0].sort_values("Sapma (%)")
        else:
            gosterilecek = satilik_df.sort_values("Sapma (%)")

        tablo = pd.DataFrame(
            {
                "İlçe": gosterilecek["ilce"],
                "Mahalle": gosterilecek["mahalle"],
                "Oda": gosterilecek["oda"],
                "Brüt m²": gosterilecek["m2"].map(lambda x: f"{x:,.0f}"),
                "Fiyat": gosterilecek["fiyat"].map(lambda x: f"{x:,.0f} TL"),
                "Birim Fiyat": gosterilecek["birim_fiyat"].map(lambda x: f"{x:,.0f} TL/m²"),
                "Sapma (%)": gosterilecek["Sapma (%)"].map(lambda x: f"%{x:.1f}"),
                "Durum": gosterilecek.get("Fiyat Durumu", "Güncel"),
                "Bina Yaşı": gosterilecek["bina_yasi"],
                "İlan Bağlantısı": gosterilecek["ilan_linki"]
                if st.session_state["abone_giris"]
                else "🔒 Abone Girişi Gerekli",
            }
        )

        if st.session_state["abone_giris"]:
            st.caption(f"Toplam **{len(tablo)}** ilan listeleniyor.")
            st.dataframe(
                tablo,
                use_container_width=True,
                hide_index=True,
                height=520,
                column_config={
                    "İlan Bağlantısı": st.column_config.LinkColumn("İlan Bağlantısı", display_text="İlanı Görüntüle")
                },
            )
        else:
            st.dataframe(tablo.head(10), use_container_width=True, hide_index=True)
            if len(tablo) > 10:
                st.info(
                    f"Önizleme modunda ilk 10 ilan gösterilmektedir. Kalan {len(tablo) - 10} ilanı ve doğrudan ilan bağlantılarını görmek için sol menüden abone şifresiyle giriş yapınız."
                )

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
            key="kiralik_kapsam",
        )

        if gorunum_modu_k == "Sadece Medyan Altı Fırsatlar":
            gosterilecek = kiralik_df[kiralik_df["Sapma (%)"] <= 0].sort_values("Sapma (%)")
        else:
            gosterilecek = kiralik_df.sort_values("Sapma (%)")

        tablo = pd.DataFrame(
            {
                "İlçe": gosterilecek["ilce"],
                "Mahalle": gosterilecek["mahalle"],
                "Oda": gosterilecek["oda"],
                "Brüt m²": gosterilecek["m2"].map(lambda x: f"{x:,.0f}"),
                "Aylık Kira": gosterilecek["fiyat"].map(lambda x: f"{x:,.0f} TL"),
                "Birim Kira": gosterilecek["birim_fiyat"].map(lambda x: f"{x:,.0f} TL/m²"),
                "Sapma (%)": gosterilecek["Sapma (%)"].map(lambda x: f"%{x:.1f}"),
                "Durum": gosterilecek.get("Fiyat Durumu", "Güncel"),
                "İlan Bağlantısı": gosterilecek["ilan_linki"]
                if st.session_state["abone_giris"]
                else "🔒 Abone Girişi Gerekli",
            }
        )

        if st.session_state["abone_giris"]:
            st.caption(f"Toplam **{len(tablo)}** ilan listeleniyor.")
            st.dataframe(
                tablo,
                use_container_width=True,
                hide_index=True,
                height=520,
                column_config={
                    "İlan Bağlantısı": st.column_config.LinkColumn("İlan Bağlantısı", display_text="İlanı Görüntüle")
                },
            )
        else:
            st.dataframe(tablo.head(10), use_container_width=True, hide_index=True)
            if len(tablo) > 10:
                st.info(
                    f"Önizleme modunda ilk 10 ilan gösterilmektedir. Kalan {len(tablo) - 10} ilanı ve doğrudan ilan bağlantılarını görmek için sol menüden abone şifresiyle giriş yapınız."
                )

elif sekme == "Amortisman & Getiri":
    st.subheader("Mahalle Bazlı Geri Dönüş (Amortisman) Süreleri")
    if satilik_df.empty or kiralik_df.empty:
        st.info("Amortisman hesabı için hem satılık hem kiralık ilan verisi gereklidir.")
    else:
        s_mah = (
            satilik_df.groupby(["ilce", "mahalle"])["birim_fiyat"]
            .median()
            .reset_index()
            .rename(columns={"birim_fiyat": "satilik_m2"})
        )
        k_mah = (
            kiralik_df.groupby(["ilce", "mahalle"])["birim_fiyat"]
            .median()
            .reset_index()
            .rename(columns={"birim_fiyat": "kiralik_m2"})
        )
        birlesik = pd.merge(s_mah, k_mah, on=["ilce", "mahalle"])

        if birlesik.empty:
            st.info("Aynı mahallede hem satılık hem kiralık eşleşmesi bulunamadı.")
        else:
            birlesik["Amortisman (Yıl)"] = (birlesik["satilik_m2"] / (birlesik["kiralik_m2"] * 12)).round(1)
            birlesik["Brüt Getiri (%)"] = (((birlesik["kiralik_m2"] * 12) / birlesik["satilik_m2"]) * 100).round(2)
            birlesik = birlesik.sort_values("Amortisman (Yıl)")

            col_tablo, col_grafik = st.columns([1.3, 1])
            with col_tablo:
                st.dataframe(
                    pd.DataFrame(
                        {
                            "İlçe": birlesik["ilce"],
                            "Mahalle": birlesik["mahalle"],
                            "Satılık Birim": birlesik["satilik_m2"].map(lambda x: f"{x:,.0f} TL/m²"),
                            "Kiralık Birim": birlesik["kiralik_m2"].map(lambda x: f"{x:,.0f} TL/m²"),
                            "Amortisman (Yıl)": birlesik["Amortisman (Yıl)"],
                            "Yıllık Brüt Getiri": birlesik["Brüt Getiri (%)"].map(lambda x: f"%{x:.2f}"),
                        }
                    ),
                    use_container_width=True,
                    hide_index=True,
                )
            with col_grafik:
                st.caption("Amortisman Süresi Karşılaştırması (Yıl)")
                grafik_df = birlesik.set_index("mahalle")[["Amortisman (Yıl)"]].head(12)
                st.bar_chart(grafik_df, color="#3b82f6")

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

guncelleme_zamani = datetime.now().strftime("%d.%m.%Y %H:%M")
st.markdown(f'<div class="subtle-footer">Veri Güncelleme: {guncelleme_zamani}</div>', unsafe_allow_html=True)
