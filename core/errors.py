import re

PIP = [
    (r"No matching distribution found|Could not find a version that satisfies",
     "Package not found. Check the name and version, your internet connection, and whether a version compatible with your Python version exists."),
    (r"ResolutionImpossible|conflicting dependencies",
     "There is a dependency conflict. The requested versions are not compatible with each other."),
    (r"Access is denied|PermissionError|WinError 5|Permission denied",
     "Access denied. The file may be in use by another program. Using a virtual environment may solve the problem."),
    (r"Microsoft Visual C\+\+|cl\.exe|Failed building wheel|subprocess-exited-with-error",
     "The package could not be built. A prebuilt package may not exist for this version. Try another version or install the C++ build tools."),
    (r"ProxyError|Max retries exceeded|Connection (aborted|refused|reset)|getaddrinfo failed|NewConnectionError|ReadTimeoutError|Temporary failure",
     "Could not reach the PyPI server. Check your internet connection and proxy settings."),
    (r"SSLError|CERTIFICATE_VERIFY_FAILED",
     "An SSL certificate error occurred. Check your date and time settings or your security software."),
    (r"No module named pip",
     "pip is not installed in the selected interpreter."),
    (r"externally-managed-environment",
     "This Python installation is externally managed. Use a virtual environment."),
    (r"is not a supported wheel",
     "The wheel file is not compatible with this Python version or platform."),
    (r"Invalid requirement|InvalidRequirement",
     "The package name or version expression is invalid."),
    (r"Requires-Python|requires a different Python",
     "The package does not support this Python version."),
    (r"Could not open requirements file",
     "Could not open the requirements file."),
]

PYINSTALLER = [
    (r"No module named PyInstaller",
     "PyInstaller is not installed in the selected interpreter. Use the Install PyInstaller button."),
    (r"PermissionError|Access is denied|WinError 5",
     "The output file could not be written. The program may be running or security software may be blocking it."),
    (r"ModuleNotFoundError: No module named|Hidden import .* not found",
     "A module was not found. Install the package or add it as a hidden import."),
    (r"Script file .* does not exist|FileNotFoundError|No such file or directory",
     "File not found. Check the path of the Python file, icon or additional files."),
    (r"Failed to load icon|Invalid icon|icon.*(invalid|not valid)|Unsupported image",
     "The icon file is invalid. The file must be in .ico format."),
    (r"RecursionError",
     "The recursion limit was exceeded during the build. Raise the recursion limit in the .spec file."),
    (r"SyntaxError|IndentationError",
     "There is a syntax error in the Python file."),
    (r"[Uu]nable to find .*upx|UPX.*(not found|failed)",
     "UPX was not found or did not work. Check the UPX folder or turn off the UPX option."),
]

PYTHON = [
    (r"SyntaxError|IndentationError|TabError",
     "There is a syntax error in the file. The line number of the error is shown in the output."),
    (r"ModuleNotFoundError|ImportError",
     "A module was not found. Install the package in the selected interpreter."),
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
    return "Unknown error."
