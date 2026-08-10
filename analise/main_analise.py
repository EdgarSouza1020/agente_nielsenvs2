"""
Orquestra o pipeline de análise: lê os dados já calculados pela Nielsen
(Categoria e Marca), organiza por Comprador, seleciona o Top 10 de
oportunidades e salva o Excel final.

Rodar depois que o coordenador atualizar os arquivos na pasta de rede.
"""

import config
import tratamento
import analise
import apresentacao


def montar_canal(df_categoria_bruto, df_marca_bruto, canal_grupo, canal_mercado, canal_label):
    """
    Roda o pipeline completo (Categoria + Marca, Top 10, resumo de marcas,
    apresentações em PPTX) para um canal (Varejo ou Atacado).
    canal_grupo/canal_mercado apontam pro par GTOP/Mercado correspondente
    dentro das mesmas bases da Nielsen.
    """
    # Organiza Categoria (junta GTOP x Mercado lado a lado, sem recalcular nada)
    # df_categoria_completo guarda TODAS as categorias do canal - o Excel/
    # e-mail só usa o Top 10 (abaixo), mas o PPTX de cada comprador mostra
    # o universo inteiro, separado em Oportunidades e Destaques Positivos.
    df_categoria_completo = tratamento.montar_oportunidade(df_categoria_bruto, ["Categoria"], canal_grupo, canal_mercado)
    df_categoria_completo = tratamento.mapear_email(df_categoria_completo)

    # Organiza Marca, mesma lógica
    # "Na" é o valor que a Nielsen usa quando o produto não tem marca própria
    # (hortifrúti, por exemplo) - análise por marca não faz sentido nesse caso.
    df_final_marca = tratamento.montar_oportunidade(df_marca_bruto, ["Categoria", "Marca"], canal_grupo, canal_mercado)
    df_final_marca = df_final_marca[df_final_marca["Marca"] != "Na"]
    df_final_marca = tratamento.mapear_email(df_final_marca)

    # Totais por comprador (soma simples, reaproveitada nas duas abas)
    totais = tratamento.calcular_totais_por_comprador(df_categoria_completo)
    colunas_totais = ["Comprador", "Var.% Grupo Total", "Var.% Mercado Total"]
    df_categoria_completo = df_categoria_completo.merge(totais[colunas_totais], on="Comprador", how="left")
    df_final_marca = df_final_marca.merge(totais[colunas_totais], on="Comprador", how="left")

    # Top 3 marcas por categoria, sobre TODAS as categorias do canal (não só
    # o Top 10) - usado no texto do Excel (só pro Top 10, abaixo) e nos
    # slides de PPTX (que cobrem todas as categorias).
    categorias_canal = df_categoria_completo["Categoria"].unique()
    marcas_por_categoria = analise.top3_marcas_por_categoria(df_marca_bruto, categorias_canal, canal_grupo, canal_mercado)

    # Top 10 oportunidades por Comprador, em cada aba - segue exatamente
    # como antes, é o que alimenta o Excel/e-mail do n8n.
    df_final = analise.selecionar_top_oportunidades(df_categoria_completo, "Comprador", n=10)
    df_final_marca = analise.selecionar_top_oportunidades(df_final_marca, "Comprador", n=10, coluna_unica="Marca")

    resumo_marcas = analise.formatar_resumo_marcas(marcas_por_categoria)
    df_final = df_final.merge(resumo_marcas, on="Categoria", how="left")
    # Categorias sem marca própria (hortifrúti, por exemplo) não geram
    # resumo - preenche com texto neutro em vez de deixar vazio/NaN.
    df_final["Resumo Marcas"] = df_final["Resumo Marcas"].fillna("Sem marca cadastrada nesta categoria")

    # Nome do PPTX gerado abaixo pra esse comprador/canal - o n8n usa essa
    # coluna pra montar a URL de download (GET /apresentacao) sem precisar
    # reimplementar a normalização de nome de arquivo.
    df_final["PPTX"] = df_final["Comprador"].map(
        lambda c: apresentacao.caminho_arquivo(c, canal_label).name if c in config.EMAIL_COMPRADORES else None
    )

    # Um PPTX por comprador (com e-mail mapeado), cobrindo TODAS as
    # categorias do comprador nesse canal - não só o Top 10 acima.
    compradores = [c for c in df_categoria_completo["Comprador"].unique() if c in config.EMAIL_COMPRADORES]
    for comprador in compradores:
        df_categoria_cpr = df_categoria_completo[df_categoria_completo["Comprador"] == comprador]
        df_marca_cpr = df_final_marca[df_final_marca["Comprador"] == comprador]
        caminho = apresentacao.gerar_para_comprador(
            df_categoria_cpr, df_marca_cpr, marcas_por_categoria, comprador, canal_label
        )
        print(f"  PPTX: {caminho}")

    return df_final, df_final_marca


def main():
    # 1. Leitura
    df_categoria_bruto, df_marca_bruto = tratamento.carregar_bases()

    # 2. Monta o pipeline pra cada canal (as bases já trazem GTOP/Mercado de Varejo e de Atacado)
    df_final_varejo, df_final_marca_varejo = montar_canal(
        df_categoria_bruto, df_marca_bruto, "GTOP Varejo", "Mercado Varejo", "Varejo"
    )
    df_final_atacado, df_final_marca_atacado = montar_canal(
        df_categoria_bruto, df_marca_bruto, "GTOP Atacado", "Mercado Atacado", "Atacado"
    )

    # 3. Salva o resultado final (4 abas: Varejo e Atacado, cada um por Categoria e por Marca)
    analise.salvar_resultado_final(
        df_final_varejo, df_final_marca_varejo,
        df_final_atacado, df_final_marca_atacado,
        config.CAMINHO_SAIDA_FINAL,
    )
    print(f"Arquivo final salvo em: {config.CAMINHO_SAIDA_FINAL}")


if __name__ == "__main__":
    main()
