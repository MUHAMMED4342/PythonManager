Python Manager

Windows için Python yönetim merkezi. Python 3.11, wxPython ve accessible_output2 kullanır. NVDA ile kullanılmak üzere tasarlanmıştır.

Çalıştırma
pip install -r requirements.txt
python main.py

EXE oluşturma
build.bat dosyasına çift tıklayın. Tek dosya EXE için dist\PythonManager.exe oluşur. Klasör halinde derlemek için build.bat klasor yazın.
Ayarlar, geçmiş ve hata günlüğü EXE dosyasının yanındaki data klasörüne yazılır. Klasör yazılamazsa %APPDATA%\PythonManager kullanılır.

Klavye
Ctrl+1 ile Ctrl+9, Ctrl+0, Ctrl+Shift+1 ve Ctrl+Shift+2 bölümlere geçer. F6 bölüm listesi ile içerik arasında geçer. F5 yeniler. Ctrl+Y yorumlayıcı seçer. F1 tüm kısayolları gösterir.

Yapı
core: iş mantığı (süreç yönetimi, pip, venv, PyInstaller, temizlik, bağımlılık, proje)
interface: wxPython sayfaları
accessibility: ekran okuyucu konuşması

Sınırlar
PyPI araması tam paket adıyla yapılır, çünkü pip search kaldırılmıştır.
Python sürümlerini kaldırma veya otomatik değiştirme yoktur; yalnızca etkin yorumlayıcı seçilir.
Pip'te paket devre dışı bırakma yoktur; bunun yerine ortam bazlı yönetim kullanılır.
