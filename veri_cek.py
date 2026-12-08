import argparse
import csv
import os
import random
import re
import time
from urllib.parse import urljoin

from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

BASE_URL = "https://www.hepsiemlak.com"

KATEGORILER = [
    {
        "ad": "Karaman Merkez Satılık Daire",
        "url": "https://www.hepsiemlak.com/karaman-merkez-satilik/daire",
        "dosya": "karaman_satilik_oto.csv",
    },
    {
        "ad": "Karaman Merkez Kiralık Daire",
        "url": "https://www.hepsiemlak.com/karaman-merkez-kiralik/daire",
        "dosya": "karaman_kiralik_oto.csv",
    },
]

SUTUNLAR = [
    "listingCard__media-link href",
    "listingCard__price",
    "listingCard__spec-item 2",
    "listingCard__spec-item 3",
    "listingCard__spec-item 4",
    "listingCard__location",
    "listingCard__title",
]


def metin_temizle(deger):
    if not deger:
        return ""
    temiz = re.sub(r"[\r\n\t]+", " ", str(deger))
    temiz = re.sub(r"\s{2,}", " ", temiz).strip()
    return temiz.replace(";", ",")


def fiyat_temizle(deger):
    temiz = metin_temizle(deger)
    m = re.search(r"(\d{1,3}(?:\.\d{3})+|\d{4,9})", temiz)
    return m.group(1) if m else temiz


def konum_duzenle(konum_ham):
    temiz = metin_temizle(konum_ham)
    if not temiz:
        return ""
    parcalar = [p.strip() for p in re.split(r"[/,|\-]+", temiz) if p.strip()]
    if len(parcalar) >= 3:
        return f"{parcalar[0]} / {parcalar[1]} / {' '.join(parcalar[2:])}"
    if len(parcalar) == 2:
        return f"{parcalar[0]} / {parcalar[1]}"
    return temiz


def sayfadan_ilanlari_cek(page):
    """Sayfadaki ilan kartlarından alanları DOM üzerinden toplar."""
    ham_kayitlar = page.evaluate(
        """() => {
            const kartlar = Array.from(document.querySelectorAll(
                'li.listing-item, div.listingCard, [class*="listingCard"]'
            ));
            const tekilKartlar = [];
            const gorulen = new Set();

            for (const el of kartlar) {
                const li = el.closest('li.listing-item') || el;
                if (gorulen.has(li)) continue;
                gorulen.add(li);
                tekilKartlar.push(li);
            }

            return tekilKartlar.map(kart => {
                const ilkMetin = (seciciler) => {
                    for (const s of seciciler) {
                        const node = kart.querySelector(s);
                        if (node && node.innerText && node.innerText.trim()) {
                            return node.innerText.trim();
                        }
                    }
                    return "";
                };

                let href = "";
                for (const s of [
                    'a.listingCard__media-link',
                    'a.card-link',
                    'a.img-link',
                    'a[href*="-satilik/"]',
                    'a[href*="-kiralik/"]'
                ]) {
                    const a = kart.querySelector(s);
                    if (a && a.getAttribute('href')) {
                        href = a.getAttribute('href').trim();
                        break;
                    }
                }

                const fiyat = ilkMetin([
                    '.listingCard__price',
                    '.list-view-price',
                    '[class*="price"]'
                ]);

                const baslik = ilkMetin([
                    '.listingCard__title',
                    '.list-view-title',
                    'h3',
                    'h2'
                ]);

                const konum = ilkMetin([
                    '.listingCard__location',
                    '.list-view-location',
                    '[class*="location"]'
                ]);

                const ozellikler = Array.from(kart.querySelectorAll(
                    '.listingCard__spec-item, .celly, [class*="spec-item"], .short-property span'
                )).map(x => x.innerText.trim()).filter(Boolean);

                let oda = "";
                let m2 = "";
                let bina_yasi = "";

                for (const oz of ozellikler) {
                    if (!oda && (/([1-9]\\s*\\+\\s*[0-2])/i.test(oz) || /stüdyo/i.test(oz))) {
                        const mOda = oz.match(/([1-9]\\s*\\+\\s*[0-2]|Stüdyo)/i);
                        if (mOda) oda = mOda[1];
                    } else if (!m2 && /\\d+\\s*m²|\\d+\\s*m2/i.test(oz)) {
                        const m = oz.match(/\\d+\\s*(?:m²|m2)/i);
                        if (m) m2 = m[0];
                    } else if (!bina_yasi && (/yaşında/i.test(oz) || /sıfır/i.test(oz))) {
                        bina_yasi = oz.replace(/^Bina Yaşı\\s*/i, "").trim();
                    }
                }

                if (!oda && kart.innerText) {
                    const mKartOda = kart.innerText.match(/\\b([1-6]\\s*\\+\\s*[0-2]|Stüdyo)\\b/i);
                    if (mKartOda) oda = mKartOda[1];
                }

                return { href, fiyat, oda, m2, bina_yasi, konum, baslik };
            });
        }"""
    )

    sonuclar = []
    for k in ham_kayitlar:
        href = metin_temizle(k.get("href", ""))
        if not href:
            continue
        tam_link = urljoin(BASE_URL, href.split("?")[0])
        if "hepsiemlak.com/" not in tam_link:
            continue

        sonuclar.append(
            {
                "listingCard__media-link href": tam_link,
                "listingCard__price": fiyat_temizle(k.get("fiyat", "")),
                "listingCard__spec-item 2": metin_temizle(k.get("oda", "")),
                "listingCard__spec-item 3": metin_temizle(k.get("m2", "")),
                "listingCard__spec-item 4": metin_temizle(k.get("bina_yasi", "")),
                "listingCard__location": konum_duzenle(k.get("konum", "")),
                "listingCard__title": metin_temizle(k.get("baslik", "")),
            }
        )
    return sonuclar


def kategori_tara(page, kategori, max_sayfa=5):
    print(f"\n>>> {kategori['ad']} taranıyor (en fazla {max_sayfa} sayfa)...")
    tum_kayitlar = []
    gorulen_linkler = set()

    for sayfa in range(1, max_sayfa + 1):
        hedef_url = kategori["url"] if sayfa == 1 else f"{kategori['url']}?page={sayfa}"
        print(f"  [Sayfa {sayfa}/{max_sayfa}] Açılıyor: {hedef_url}")

        try:
            page.goto(hedef_url, wait_until="domcontentloaded", timeout=45000)
            page.wait_for_selector(
                'li.listing-item, div.listingCard, [class*="listingCard"]',
                timeout=15000,
            )
        except PlaywrightTimeoutError:
            print(f"  [Sayfa {sayfa}] İlan kartları yüklenemedi veya sayfa sonuna ulaşıldı.")
            break

        # Dinamik alanların yüklenmesi için kısa kaydırma
        page.evaluate("window.scrollTo(0, document.body.scrollHeight * 0.5)")
        time.sleep(0.8)

        sayfa_kayitlari = sayfadan_ilanlari_cek(page)
        yeni_sayisi = 0
        for kayit in sayfa_kayitlari:
            link = kayit["listingCard__media-link href"]
            if link not in gorulen_linkler:
                gorulen_linkler.add(link)
                tum_kayitlar.append(kayit)
                yeni_sayisi += 1

        print(f"  [Sayfa {sayfa}] {len(sayfa_kayitlari)} kart bulundu, {yeni_sayisi} yeni ilan eklendi.")
        if yeni_sayisi == 0:
            print("  Yeni ilan bulunamadı, sonraki kategoriye geçiliyor.")
            break

        if sayfa < max_sayfa:
            bekleme = random.uniform(2.0, 4.0)
            print(f"  Sonraki sayfa için {bekleme:.2f} sn bekleniyor...")
            time.sleep(bekleme)

    return tum_kayitlar


def csv_kaydet(kayitlar, dosya_yolu):
    with open(dosya_yolu, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=SUTUNLAR)
        writer.writeheader()
        writer.writerows(kayitlar)
    print(f"  Kaydedildi: {dosya_yolu} ({len(kayitlar)} ilan)")


def main():
    parser = argparse.ArgumentParser(
        description="Hepsiemlak Karaman Merkez ilanlarını pano.py uyumlu CSV olarak çeker."
    )
    parser.add_argument(
        "--max-sayfa",
        type=int,
        default=5,
        help="Her kategori için taranacak maksimum sayfa sayısı (varsayılan: 5)",
    )
    args = parser.parse_args()

    cikti_klasoru = os.path.dirname(os.path.abspath(__file__))

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=False,
            args=["--disable-blink-features=AutomationControlled"],
        )
        context = browser.new_context(
            viewport={"width": 1366, "height": 900},
            locale="tr-TR",
        )
        page = context.new_page()

        try:
            for kat in KATEGORILER:
                kayitlar = kategori_tara(page, kat, max_sayfa=args.max_sayfa)
                hedef_dosya = os.path.join(cikti_klasoru, kat["dosya"])
                csv_kaydet(kayitlar, hedef_dosya)
                time.sleep(random.uniform(2.0, 4.0))
        finally:
            browser.close()


if __name__ == "__main__":
    main()
