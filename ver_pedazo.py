with open("respuesta.html", "r", encoding="utf-8", errors="ignore") as f:
    html = f.read()

pos = html.upper().find("INTEL")
if pos == -1:
    print("No apareció la palabra INTEL en el HTML descargado.")
else:
    inicio = max(0, pos - 400)
    fin = min(len(html), pos + 800)
    print(html[inicio:fin])