import glob
import os
import re
from datetime import datetime

import numpy as np
import pandas as pd

TR_SLUGS = {
    "yenisehir": "Yenişehir",
    "yenimahalle": "Yenimahalle",
    "seyh-samil": "Şeyh Şamil",
    "celtek": "Çeltek",
    "morcali": "Morcalı",
    "kirbagi": "Kırbağı",
    "lala-pasa": "Lala Paşa",
    "gevhertun": "Gevher Hatun",
    "gevher-hatun": "Gevher Hatun",
    "alacasuluk": "Alacasuluk",
    "ahmet-yesevi": "Ahmet Yesevi",
    "imaret": "İmaret",
    "abbas": "Abbas",
    "kirmahalle": "Kırmahalle",
    "urgan": "Urgan",
    "mahmudiye": "Mahmudiye",
    "tahsin-unal": "Tahsin Ünal",
    "tabduk-emre": "Tabduk Emre",
    "piri-reis": "Piri Reis",
    "yunus-emre": "Yunus Emre",
    "karaman": "Karaman",
    "merkez": "Merkez",
    "konya": "Konya",
    "selcuklu": "Selçuklu",
    "meram": "Meram",
    "karatay": "Karatay",
    "ankara": "Ankara",
    "cankaya": "Çankaya",
    "kecioren": "Keçiören",
    "yenimahalle-ank": "Yenimahalle",
    "etimesgut": "Etimesgut",
    "mamak": "Mamak",
    "sincan": "Sincan",
    "altindag": "Altındağ",
    "golbasi": "Gölbaşı",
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
                "il": il,
                "ilce": ilce,
                "mahalle": mahalle,
                "tur": tur,
                "fiyat": fiyat,
                "m2": m2,
                "oda": oda,
                "bina_yasi": yas,
                "ilan_linki": link,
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


def yerel_verileri_yukle(klasor="."):
    dosyalar = glob.glob(os.path.join(klasor, "*.csv"))
    dosyalar.sort(
        key=lambda x: (
            1 if ("test" in os.path.basename(x).lower() or "yeni" in os.path.basename(x).lower()) else 0,
            os.path.getmtime(x),
            x,
        )
    )

    tum_listeler = []
    for dosya in dosyalar:
        ham = akilli_csv_oku(dosya)
        if ham is not None and not ham.empty:
            try:
                islenmis = csv_isle(ham, os.path.basename(dosya))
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


def tl_format(deger):
    return f"{deger:,.0f}".replace(",", ".")


def bulten_metni_olustur(df_tum):
    tarih = datetime.now().strftime("%d.%m.%Y")
    df_km = df_tum[(df_tum["il"] == "Karaman") & (df_tum["ilce"] == "Merkez")].copy()
    if df_km.empty:
        df_km = df_tum[df_tum["il"] == "Karaman"].copy()

    satilik_df = df_km[df_km["tur"] == "Satılık"].copy()
    kiralik_df = df_km[df_km["tur"] == "Kiralık"].copy()

    toplam_km = len(satilik_df) + len(kiralik_df)
    toplam_sistem = len(df_tum)

    medyan_satilik_m2 = satilik_df["birim_fiyat"].median() if not satilik_df.empty else 0.0
    medyan_kiralik_m2 = kiralik_df["birim_fiyat"].median() if not kiralik_df.empty else 0.0
    medyan_aylik_kira = kiralik_df["fiyat"].median() if not kiralik_df.empty else 0.0

    # Amortisman tablosu (pano.py mantigiyla birebir)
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
    if not birlesik.empty:
        birlesik["amortisman"] = (birlesik["satilik_m2"] / (birlesik["kiralik_m2"] * 12)).round(1)
        birlesik["brut_getiri"] = (((birlesik["kiralik_m2"] * 12) / birlesik["satilik_m2"]) * 100).round(2)
        birlesik = birlesik.sort_values("amortisman")
    en_karli_5 = birlesik.head(5) if not birlesik.empty else pd.DataFrame()

    # En hizli geri donuslu mahalle ozeti
    if not en_karli_5.empty:
        lider = en_karli_5.iloc[0]
        lider_ozet = (
            f"Bu hafta geri dönüş süresi açısından en dikkat çekici bölge **{lider['mahalle']}** "
            f"(**{lider['amortisman']:.1f} yıl** amortisman, **%{lider['brut_getiri']:.2f}** yıllık brüt getiri) oldu."
        )
    else:
        lider_ozet = "Bu hafta satılık ve kiralık eşleşmesi sağlayan yeterli mahalle verisi oluşmadı."

    # Radarimiza takilan firsatlar: medyanin en cok altinda kalan ilk 5 satilik daire
    firsatlar = pd.DataFrame()
    if not satilik_df.empty and medyan_satilik_m2 > 0:
        satilik_df["Sapma (%)"] = ((satilik_df["birim_fiyat"] - medyan_satilik_m2) / medyan_satilik_m2) * 100
        firsatlar = satilik_df[satilik_df["Sapma (%)"] <= 0].sort_values("Sapma (%)").head(5)

    # Fiyati dusen ilanlar (pano.py mantigi)
    dusenler = df_km[df_km["Fiyat Durumu"].astype(str).str.startswith("🔻", na=False)].copy()
    if dusenler.empty:
        dusenler = df_tum[df_tum["Fiyat Durumu"].astype(str).str.startswith("🔻", na=False)].copy()

    satirlar = []
    # 1. CARPICI BASLIK VE HAFTANIN PIYASA NABZI
    satirlar.append(f"# Karaman Konut & Kira Getiri Bülteni: Veriler Ne Söylüyor? ({tarih})")
    satirlar.append("")
    satirlar.append(
        "Emlak piyasasında doğru yatırım kararı, söylentilerle değil gerçek ilan verilerinin medyan sapmalarıyla verilir. "
        f"Bu hafta sistemimizdeki **Karaman Merkez** odaklı **{toplam_km} tekil daire ilanı** "
        f"(toplam veri havuzunda Konya ve Ankara dahil **{toplam_sistem} ilan**) tekilleştirilerek analiz edildi."
    )
    satirlar.append("")
    satirlar.append("## 1. Haftanın Piyasa Nabzı (Karaman Merkez)")
    satirlar.append("")
    satirlar.append(f"- **Analiz Edilen İlan Sayısı:** {toplam_km} ilan ({len(satilik_df)} satılık, {len(kiralik_df)} kiralık)")
    satirlar.append(f"- **Medyan Satılık Birim Fiyatı:** {tl_format(medyan_satilik_m2)} TL/m²")
    satirlar.append(f"- **Medyan Kiralık Birim Fiyatı:** {tl_format(medyan_kiralik_m2)} TL/m²")
    satirlar.append(f"- **Medyan Aylık Kira:** {tl_format(medyan_aylik_kira)} TL")
    satirlar.append("")
    satirlar.append(lider_ozet)
    satirlar.append("")

    # 2. EN KARLI YATIRIM MAHALLELERI
    satirlar.append("## 2. En Kârlı Yatırım Mahalleleri (İlk 5)")
    satirlar.append("")
    satirlar.append(
        "Hem satılık hem de kiralık ilan verisi bulunan mahallelerde, medyan metrekare fiyatları üzerinden hesaplanan "
        "**amortisman süresi en kısa ilk 5 mahalle** şu şekilde sıralandı:"
    )
    satirlar.append("")
    if not en_karli_5.empty:
        satirlar.append("| Mahalle | Satılık m² | Kiralık m² | Amortisman (Yıl) | Yıllık Brüt Getiri (%) |")
        satirlar.append("| :--- | :---: | :---: | :---: | :---: |")
        for _, r in en_karli_5.iterrows():
            satirlar.append(
                f"| {r['mahalle']} | {tl_format(r['satilik_m2'])} TL/m² | "
                f"{tl_format(r['kiralik_m2'])} TL/m² | {r['amortisman']:.1f} yıl | %{r['brut_getiri']:.2f} |"
            )
    else:
        satirlar.append("*Bu hafta mahalle bazlı satılık-kiralık eşleşmesi bulunamadı.*")
    satirlar.append("")

    # 3. RADARIMIZA TAKILAN FIRSATLAR
    satirlar.append("## 3. Radarımıza Takılan Fırsatlar")
    satirlar.append("")
    satirlar.append(
        f"Karaman Merkez satılık medyanı olan **{tl_format(medyan_satilik_m2)} TL/m²** seviyesinin "
        "en çok altında fiyatlanan ilk 5 daire:"
    )
    satirlar.append("")
    if not firsatlar.empty:
        for idx, (_, r) in enumerate(firsatlar.iterrows(), start=1):
            link_str = f"[İlanı Görüntüle]({r['ilan_linki']})" if str(r["ilan_linki"]).startswith("http") else "Bağlantı yok"
            satirlar.append(
                f"{idx}. **{r['mahalle']}** — {r['oda']} · {r['m2']:.0f} m² · "
                f"**{tl_format(r['fiyat'])} TL** ({tl_format(r['birim_fiyat'])} TL/m², "
                f"medyana göre **%{r['Sapma (%)']:.1f}**) · {link_str}"
            )
    else:
        satirlar.append("*Bu hafta medyan altında fiyatlanan satılık daire bulunamadı.*")

    satirlar.append("")
    satirlar.append("### Fiyatı Düşen İlanlar")
    satirlar.append("")
    if not dusenler.empty:
        for _, r in dusenler.head(5).iterrows():
            link_str = f"[İlanı Görüntüle]({r['ilan_linki']})" if str(r["ilan_linki"]).startswith("http") else "Bağlantı yok"
            satirlar.append(
                f"- **{r['il']} / {r['mahalle']} ({r['tur']})** — {r['oda']} · {r['m2']:.0f} m² · "
                f"**{tl_format(r['fiyat'])} TL** ({r['Fiyat Durumu']}) · {link_str}"
            )
    else:
        satirlar.append(
            "Bu haftaki taramada önceki kayıtlara kıyasla fiyatı aşağı yönlü güncellenen tekil bir ilan yakalanmadı."
        )
    satirlar.append("")

    # 4. KISA YATIRIMCI NOTU VE SUBSTACK ABONE CAGRISI
    satirlar.append("## 4. Kısa Yatırımcı Notu ve Tam Erişim")
    satirlar.append("")
    satirlar.append(
        "Medyan altı fiyatlanan ilanlar ilk bakışta cazip görünse de, satın alma öncesi mutlaka binanın yaşı, kat durumu, "
        "ısınma tipi ve tapu/iskân detayları yerinde teyit edilmelidir. Özellikle amortisman süresi **15 yılın altında** kalan "
        "mahalleler nakit akışı odaklı yatırımcılar için öne çıkmaktadır."
    )
    satirlar.append("")
    satirlar.append(
        "Tüm mahallelerin güncel satılık/kiralık dağılımlarını, bütçe filtrelerini ve etkileşimli amortisman hesaplayıcısını "
        "incelemek için canlı veri panomuzu ziyaret edebilirsiniz:\n"
        "👉 **Canlı Veri Panosu:** https://emlak-endeksi.streamlit.app"
    )
    satirlar.append("")
    satirlar.append(
        "> **Ücretli Abone Notu:** Ücretsiz önizleme modunda sınırlı filtreleme hakkı sunulmaktadır. "
        "Tüm ilçelere, mahalle detaylarına ve doğrudan ilan bağlantılarına sınırsız erişim için haftalık bülteninizin alt kısmında "
        "paylaşılan **Abone Erişim Şifresi** ile panoya giriş yapabilirsiniz. Henüz abone değilseniz bültene abone olarak "
        "her hafta güncel verilere ve tam erişim şifresine anında ulaşabilirsiniz."
    )
    satirlar.append("")

    return "\n".join(satirlar)


def main():
    klasor = os.path.dirname(os.path.abspath(__file__))
    df_tum = yerel_verileri_yukle(klasor)
    if df_tum.empty:
        raise SystemExit("Analiz edilecek geçerli CSV verisi bulunamadı.")

    icerik = bulten_metni_olustur(df_tum)
    cikti_yolu = os.path.join(klasor, "haftalik_bulten.md")
    with open(cikti_yolu, "w", encoding="utf-8") as f:
        f.write(icerik)

    print(f"Bülten başarıyla oluşturuldu: {cikti_yolu} (Toplam tekil ilan: {len(df_tum)})")


if __name__ == "__main__":
    main()
