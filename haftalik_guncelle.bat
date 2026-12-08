@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo ==================================================
echo   Emlak Bulten - Haftalik Veri Guncelleme
echo ==================================================
echo.

echo [1/4] Hepsiemlak verileri cekiliyor...
python veri_cek.py
if %errorlevel% neq 0 (
    echo [HATA] veri_cek.py calistirilirken bir sorun olustu.
    pause
    exit /b %errorlevel%
)

where git >nul 2>&1
if %errorlevel% neq 0 (
    echo [HATA] Sistemde Git kurulu degil. Once Git kurup depoyu baglayin.
    pause
    exit /b 1
)

if not exist ".git" (
    echo [HATA] Bu klasorde .git deposu bulunamadi. Once GitHub deposunu baglayin.
    pause
    exit /b 1
)

echo.
echo [2/4] Guncel CSV dosyalari ekleniyor...
git add karaman_satilik_oto.csv karaman_kiralik_oto.csv

echo [3/4] Commit olusturuluyor...
for /f "tokens=1-3 delims=." %%a in ("%date%") do set TARIH=%%c-%%b-%%a
git commit -m "Haftalik Karaman otomatik veri guncellemesi (%TARIH%)"
if %errorlevel% neq 0 (
    echo [BILGI] Degisiklik yok veya commit olusturulamadi.
)

echo [4/4] GitHub deposuna gonderiliyor...
git push origin main
if %errorlevel% neq 0 (
    echo [HATA] git push basarisiz oldu. GitHub giris/yetki ayarlarinizi kontrol edin.
    pause
    exit /b %errorlevel%
)

echo.
echo Tamamlandi! Canli Streamlit sitesi kisa sure icinde guncellenecektir.
pause
