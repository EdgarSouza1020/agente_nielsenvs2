import os
import subprocess
import sys
import threading
from typing import Optional

from fastapi import FastAPI
from fastapi.responses import JSONResponse, FileResponse

import apresentacao
import config
import estado
import tratamento

app = FastAPI()

analise_em_andamento = threading.Lock()


@app.get("/")
def status():
    return {"status": "no ar", "analise_em_andamento": analise_em_andamento.locked()}


@app.get("/verificar-parquet")
def verificar_parquet(timestamp_raspagem: Optional[float] = None):
    """
    Diz se o parquet já foi atualizado pelo Qlik depois da última raspagem.

    Como a coluna %IdSemana não é confiável (fica travada), a checagem
    usa duas pistas combinadas:

    1) timestamp_raspagem (opcional, vem do n8n - é o "timestamp_conclusao"
       que a API /raspagem devolveu): se informado, confirma que o parquet
       foi escrito DEPOIS que a raspagem terminou.
    2) fingerprint do conteúdo: confirma que os DADOS realmente mudaram
       (não só a data do arquivo), comparando com o fingerprint salvo da
       última análise bem-sucedida.

    "atualizado": true só quando as duas batem.
    """
    mtime_atual = max(
        os.path.getmtime(config.CAMINHO_FATO_CATEGORIA),
        os.path.getmtime(config.CAMINHO_FATO_MARCA),
    )

    df_categoria, df_marca = tratamento.carregar_bases()
    fingerprint_atual = tratamento.calcular_fingerprint(df_categoria, df_marca)

    estado_analise = estado.ler_estado(config.CAMINHO_ESTADO_ANALISE)
    fingerprint_anterior = estado_analise.get("fingerprint")
    conteudo_mudou = fingerprint_atual != fingerprint_anterior

    parquet_pos_raspagem = True
    if timestamp_raspagem is not None:
        parquet_pos_raspagem = mtime_atual > timestamp_raspagem

    return {
        "atualizado": parquet_pos_raspagem and conteudo_mudou,
        "parquet_atualizado_apos_raspagem": parquet_pos_raspagem,
        "conteudo_mudou": conteudo_mudou,
        "mtime_parquet": mtime_atual,
    }


@app.post("/analise")
def rodar_analise():
    """
    Roda o main_analise.py (lê os parquet de Categoria e Marca, calcula o
    Top 10 de oportunidades por comprador e salva o Excel final).
    """
    if not analise_em_andamento.acquire(blocking=False):
        return JSONResponse(status_code=409, content={
            "erro": "já existe uma análise em andamento, aguarde ela terminar antes de tentar de novo",
        })

    try:
        resultado = subprocess.run(
            [sys.executable, "main_analise.py"],
            capture_output=True,
            text=True,
            cwd=config.BASE_DIR,
        )
    finally:
        analise_em_andamento.release()

    if resultado.returncode != 0:
        return JSONResponse(status_code=500, content={
            "erro": "a análise falhou",
            "detalhes": resultado.stderr[-4000:],
        })

    # NOVO: só grava o fingerprint como "processado" DEPOIS de confirmar que
    # a análise rodou com sucesso - assim, se falhar, a próxima checagem de
    # /verificar-parquet continua comparando contra o último fingerprint
    # que realmente virou um Excel final.
    df_categoria, df_marca = tratamento.carregar_bases()
    fingerprint = tratamento.calcular_fingerprint(df_categoria, df_marca)
    estado.salvar_estado(config.CAMINHO_ESTADO_ANALISE, {"fingerprint": fingerprint})

    return {"status": "ok", "log": resultado.stdout[-4000:]}


@app.get("/arquivo")
def baixar_arquivo():
    """
    Devolve o Excel final já gerado (é isso que o n8n baixa). Chame /analise
    antes, pra garantir que está atualizado.
    """
    return FileResponse(
        config.CAMINHO_SAIDA_FINAL,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename="arquivo_final_n8n.xlsx",
    )


@app.get("/apresentacao")
def baixar_apresentacao(comprador: str, canal: str):
    """
    Devolve o PPTX de UM comprador/canal (é isso que o n8n baixa pra
    anexar no e-mail). O nome do arquivo já vem pronto na coluna "PPTX"
    do Excel de /arquivo - comprador/canal só precisam bater com o que
    gerou aquele nome (mesma normalização em apresentacao.slug).
    """
    caminho = config.PASTA_APRESENTACOES / f"{apresentacao.slug(comprador)}_{apresentacao.slug(canal)}.pptx"
    if not caminho.exists():
        return JSONResponse(status_code=404, content={
            "erro": f"nenhuma apresentação encontrada para comprador={comprador!r} canal={canal!r}",
        })
    return FileResponse(
        caminho,
        media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
        filename=caminho.name,
    )
