import re

PIP = [
    (r"No matching distribution found|Could not find a version that satisfies",
     "Paket bulunamadı. Adı ve sürümü, internet bağlantısını ve Python sürümünüzle uyumlu bir sürüm olup olmadığını kontrol edin."),
    (r"ResolutionImpossible|conflicting dependencies",
     "Bağımlılık çakışması var. İstenen sürümler birbiriyle uyuşmuyor."),
    (r"Access is denied|PermissionError|WinError 5|Permission denied",
     "Erişim reddedildi. Dosya başka bir program tarafından kullanılıyor olabilir. Sanal ortam kullanmak sorunu çözebilir."),
    (r"Microsoft Visual C\+\+|cl\.exe|Failed building wheel|subprocess-exited-with-error",
     "Paket derlenemedi. Bu sürüm için hazır paket olmayabilir. Başka bir sürüm deneyin veya C++ derleme araçlarını kurun."),
    (r"ProxyError|Max retries exceeded|Connection (aborted|refused|reset)|getaddrinfo failed|NewConnectionError|ReadTimeoutError|Temporary failure",
     "PyPI sunucusuna ulaşılamadı. İnternet bağlantınızı ve proxy ayarlarınızı kontrol edin."),
    (r"SSLError|CERTIFICATE_VERIFY_FAILED",
     "SSL sertifika hatası oluştu. Tarih ve saat ayarlarınızı veya güvenlik yazılımınızı kontrol edin."),
    (r"No module named pip",
     "Seçili yorumlayıcıda pip kurulu değil."),
    (r"externally-managed-environment",
     "Bu Python kurulumu dışarıdan yönetiliyor. Sanal ortam kullanın."),
    (r"is not a supported wheel",
     "Wheel dosyası bu Python sürümü veya platform ile uyumlu değil."),
    (r"Invalid requirement|InvalidRequirement",
     "Paket adı veya sürüm ifadesi geçersiz."),
    (r"Requires-Python|requires a different Python",
     "Paket bu Python sürümünü desteklemiyor."),
    (r"Could not open requirements file",
     "requirements dosyası açılamadı."),
]

PYINSTALLER = [
    (r"No module named PyInstaller",
     "Seçili yorumlayıcıda PyInstaller kurulu değil. PyInstaller kur düğmesini kullanın."),
    (r"PermissionError|Access is denied|WinError 5",
     "Çıktı dosyası yazılamadı. Program çalışıyor olabilir veya güvenlik yazılımı engelliyor olabilir."),
    (r"ModuleNotFoundError: No module named|Hidden import .* not found",
     "Bir modül bulunamadı. Paketi kurun veya hidden import olarak ekleyin."),
    (r"Script file .* does not exist|FileNotFoundError|No such file or directory",
     "Dosya bulunamadı. Python dosyasının, ikonun veya ek dosyaların yolunu kontrol edin."),
    (r"Failed to load icon|Invalid icon|icon.*(invalid|not valid)|Unsupported image",
     "İkon dosyası geçersiz. Dosya .ico biçiminde olmalıdır."),
    (r"RecursionError",
     "Derleme sırasında özyineleme sınırı aşıldı. .spec dosyasında özyineleme sınırını yükseltin."),
    (r"SyntaxError|IndentationError",
     "Python dosyasında sözdizimi hatası var."),
    (r"[Uu]nable to find .*upx|UPX.*(not found|failed)",
     "UPX bulunamadı veya çalışmadı. UPX klasörünü kontrol edin ya da UPX seçeneğini kapatın."),
]

PYTHON = [
    (r"SyntaxError|IndentationError|TabError",
     "Dosyada sözdizimi hatası var. Hatanın satır numarası çıktıda yazıyor."),
    (r"ModuleNotFoundError|ImportError",
     "Bir modül bulunamadı. Paketi seçili yorumlayıcıya kurun."),
]

RULES = {"pip": PIP, "pyinstaller": PYINSTALLER, "python": PYTHON}


def explain(kind, text):
    found = []
    for pattern, message in RULES.get(kind, []):
        if re.search(pattern, text or ""):
            found.append(message)
        if len(found) == 2:
            break
    return " ".join(found)


def last_line(text):
    for line in reversed((text or "").splitlines()):
        if line.strip():
            return line.strip()
    return "Bilinmeyen hata."
