import csv
import re
from urllib.request import Request, urlopen
from bs4 import BeautifulSoup

URL = "https://tecnomegastore.ec/category/1/3N231-procesadores"

print("1. Preparando la petición...")
req = Request(
    URL,
    headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    },
)

print("2. Descargando la página...")
try:
    with urlopen(req, timeout=20) as respuesta:
        html = respuesta.read().decode("utf-8", errors="ignore")
    print(f"3. ¡Listo! Tamaño del texto: {len(html)} caracteres")
except Exception as error:
    print("3. Hubo un problema al abrir la página:", error)
    raise SystemExit

with open("respuesta.html", "w", encoding="utf-8") as f:
    f.write(html)

soup = BeautifulSoup(html, "html.parser")
encontrados = []
vistos = set()

def buscar_precio(bloque, texto):
    # 1) Busca atributos comunes de precio en etiquetas internas
    for tag in bloque.find_all(["span", "div", "p", "meta", "data"]):
        for attr in ("data-price", "content", "value"):
            val = tag.get(attr)
            if val and re.fullmatch(r"\$?\s*\d{1,4}(?:[.,]\d{1,2})?", str(val).strip()):
                limpio = str(val).strip()
                return limpio if limpio.startswith("$") else f"${limpio}"

    # 2) Busca $ seguido de números o USD/US$
    m1 = re.search(r"(?:US\$|\$|USD)\s*(\d{1,4}(?:[.,]\d{2})?)", texto, re.IGNORECASE)
    if m1:
        return f"${m1.group(1)}"

    # 3) Busca números con dos decimales (ej. 185.00 o 185,50) cerca de palabras de precio
    m2 = re.search(r"\b(\d{2,4}[.,]\d{2})\b", texto)
    if m2:
        return f"${m2.group(1)}"

    return "No visible"

for bloque in soup.find_all(["div", "article", "li"]):
    texto = " ".join(bloque.get_text(" ", strip=True).split())

    if "INTEL" in texto.upper() and 20 < len(texto) < 500:
        titulo = bloque.find(["h2", "h3", "h4", "a"])
        nombre = titulo.get_text(" ", strip=True) if titulo else ""

        if not nombre or "INTEL" not in nombre.upper():
            continue

        precio = buscar_precio(bloque, texto)

        codigo_match = re.search(
            r"(?:C[oó]digo|SKU|Ref\.?|Part\s*Number)[:\s#-]*([A-Z0-9-]+)",
            texto,
            re.IGNORECASE,
        )
        codigo = codigo_match.group(1) if codigo_match else "Sin código"

        clave = (nombre, codigo)
        if clave not in vistos:
            vistos.add(clave)
            encontrados.append({
                "Nombre": nombre,
                "Precio": precio,
                "Codigo": codigo,
                "Marca": "Intel",
            })

print(f"\n4. Procesadores Intel encontrados: {len(encontrados)}")
for item in encontrados:
    print(f"- {item['Nombre']} | Código: {item['Codigo']} | Precio: {item['Precio']} | Marca: {item['Marca']}")

with open("procesadores_intel.csv", "w", newline="", encoding="utf-8-sig") as archivo:
    escritor = csv.DictWriter(archivo, fieldnames=["Nombre", "Precio", "Codigo", "Marca"], delimiter=";")
    escritor.writeheader()
    escritor.writerows(encontrados)

print("5. Guardado en procesadores_intel.csv")