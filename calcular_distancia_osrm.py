import pandas as pd
import requests
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

# ============================================================
# CONFIGURAÇÃO
# ============================================================
ARQUIVO_ENTRADA = "junho.xlsx"
ARQUIVO_SAIDA   = "junho_com_distancia_gps.xlsx"
MAX_WORKERS     = 6          # Quantidade de requisições simultâneas (não aumente muito)
# ============================================================

def parse_coord(coord_str):
    if pd.isna(coord_str) or not isinstance(coord_str, str):
        return None
    try:
        parts = [p.strip() for p in str(coord_str).split(",")]
        if len(parts) >= 2:
            return float(parts[0]), float(parts[1])
    except:
        pass
    return None


def processar_linha(idx, origem, destino):
    """Calcula distância OSRM + gera link Google Maps"""
    if origem is None or destino is None:
        return idx, None, None

    lat1, lon1 = origem
    lat2, lon2 = destino

    # --- Distância via OSRM ---
    url_osrm = (
        f"http://router.project-osrm.org/route/v1/driving/"
        f"{lon1},{lat1};{lon2},{lat2}?overview=false"
    )

    distancia = None
    try:
        r = requests.get(url_osrm, timeout=15)
        data = r.json()
        if data.get("code") == "Ok" and data.get("routes"):
            metros = data["routes"][0]["distance"]
            distancia = round(metros / 1000, 2)
    except:
        pass

    # --- Link Google Maps ---
    link = (
        f"https://www.google.com/maps/dir/?api=1"
        f"&origin={lat1},{lon1}"
        f"&destination={lat2},{lon2}"
        f"&travelmode=driving"
    )

    return idx, distancia, link


def main():
    print("=" * 60)
    print("Versão OTIMIZADA - OSRM + Link Google Maps")
    print("=" * 60)

    df = pd.read_excel(ARQUIVO_ENTRADA)
    total = len(df)
    print(f"Total de linhas: {total}")
    print(f"Usando {MAX_WORKERS} workers em paralelo...\n")

    # Prepara os dados
    tarefas = []
    for i, row in df.iterrows():
        origem  = parse_coord(row["COORDENADA GPG INICIAL"])
        destino = parse_coord(row["COORDENADA GPS FINAL"])
        tarefas.append((i, origem, destino))

    resultados = {}
    sucessos = 0
    falhas = 0

    inicio = time.time()

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        futures = {
            executor.submit(processar_linha, idx, orig, dest): idx
            for idx, orig, dest in tarefas
        }

        for future in as_completed(futures):
            idx, dist, link = future.result()
            resultados[idx] = (dist, link)

            if dist is not None:
                sucessos += 1
                print(f"[{sucessos + falhas:3d}/{total}] {dist:7.2f} km")
            else:
                falhas += 1
                print(f"[{sucessos + falhas:3d}/{total}] FALHOU")

    # Ordena os resultados pela ordem original
    distancias = []
    links = []
    for i in range(total):
        dist, link = resultados.get(i, (None, None))
        distancias.append(dist)
        links.append(link)

    df["DISTÂNCIA GPS"] = distancias
    df["LINK ROTA"] = links

    df.to_excel(ARQUIVO_SAIDA, index=False)

    tempo = time.time() - inicio
    print("\n" + "=" * 60)
    print(f"Concluído em {tempo:.1f} segundos")
    print(f"Sucessos : {sucessos}")
    print(f"Falhas   : {falhas}")
    print(f"Arquivo  : {ARQUIVO_SAIDA}")
    print("=" * 60)


if __name__ == "__main__":
    main()