@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo ==================================================
echo   Emlak Bulten - Haftalik Veri Guncelleme
echo ==================================================
echo.

echo [1/5] Hepsiemlak verileri cekiliyor...
python veri_cek.py
if %errorlevel% neq 0 (
    echo [HATA] veri_cek.py calistirilirken bir sorun olustu.
    pause
    exit /b %errorlevel%
)

echo.
echo [2/5] Haftalik Substack bulteni olusturuluyor...
python bulten_olustur.py
if %errorlevel% neq 0 (
    echo [HATA] bulten_olustur.py calistirilirken bir sorun olustu.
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
echo [3/5] Guncel CSV ve bulten dosyalari ekleniyor...
git add karaman_satilik_oto.csv karaman_kiralik_oto.csv haftalik_bulten.md

echo [4/5] Commit olusturuluyor...
for /f "tokens=1-3 delims=." %%a in ("%date%") do set TARIH=%%c-%%b-%%a
git commit -m "Haftalik Karaman otomatik veri ve bulten guncellemesi (%TARIH%)"
if %errorlevel% neq 0 (
    echo [BILGI] Degisiklik yok veya commit olusturulamadi.
)

echo [5/5] GitHub deposuna gonderiliyor...
git push origin main
if %errorlevel% neq 0 (
    echo [HATA] git push basarisiz oldu. GitHub giris/yetki ayarlarinizi kontrol edin.
    pause
    exit /b %errorlevel%
)

echo.
echo Tamamlandi! Canli Streamlit sitesi kisa sure icinde guncellenecektir.
pause
