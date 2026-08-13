"""
Orquestra o pipeline de análise: lê os dados já calculados pela Nielsen
(Categoria e Marca), organiza por Comprador, seleciona o Top 10 de
oportunidades e salva o Excel final.

Rodar depois que o coordenador atualizar os arquivos na pasta de rede.
"""

import config
import estado
import tratamento
import analise
import apresentacao
import sku


def montar_canal(df_categoria_bruto, df_marca_bruto, df_produto, df_barra,
                 canal_grupo, canal_mercado, canal_label, semana):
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
    # df_marca_completo guarda TODAS as marcas (não só o Top 10) - o PPTX
    # de cada comprador usa isso pra montar os rankings de Oportunidades E
    # de Destaques Positivos (o Excel/e-mail continua só com o Top 10
    # negativo, como antes).
    df_marca_completo = tratamento.montar_oportunidade(df_marca_bruto, ["Categoria", "Marca"], canal_grupo, canal_mercado)
    df_marca_completo = df_marca_completo[df_marca_completo["Marca"] != "Na"]
    df_marca_completo = tratamento.mapear_email(df_marca_completo)

    # Totais por comprador (soma simples, reaproveitada nas duas abas).
    # "Venda"/"Venda Ano Ant" são renomeadas antes do merge porque essas
    # colunas já existem em df_categoria_completo/df_marca_completo em
    # nível de categoria - sem renomear, o merge geraria "_x"/"_y". Viram
    # a base do cálculo de "oportunidade de cesta" (nível comprador, não
    # categoria) no PPTX: só temos "Oportunidade" da Nielsen no nível
    # categoria, então a versão em R$ no nível cesta é derivada aqui:
    # receita atual do grupo vs. a receita que teria se tivesse
    # acompanhado a variação do mercado no mesmo período.
    totais = tratamento.calcular_totais_por_comprador(df_categoria_completo).rename(
        columns={"Venda": "Venda Total Grupo", "Venda Ano Ant": "Venda Ano Ant Total Grupo"}
    )
    colunas_totais = ["Comprador", "Var.% Grupo Total", "Var.% Mercado Total",
                      "Venda Total Grupo", "Venda Ano Ant Total Grupo"]
    df_categoria_completo = df_categoria_completo.merge(totais[colunas_totais], on="Comprador", how="left")
    df_marca_completo = df_marca_completo.merge(totais[colunas_totais], on="Comprador", how="left")

    # Marcas em destaque (queda e superávit) por categoria, sobre TODAS as
    # categorias do canal (não só o Top 10) - usado no texto do Excel (só a
    # metade negativa, pro Top 10 abaixo) e no slide "Categoria Prioritária"
    # do PPTX (as duas metades, pra qualquer categoria que vire prioridade).
    categorias_canal = df_categoria_completo["Categoria"].unique()
    marcas_por_categoria = analise.resumo_marcas_por_categoria(df_marca_bruto, categorias_canal, canal_grupo, canal_mercado)

    # Top 10 oportunidades por Comprador, em cada aba - segue exatamente
    # como antes, é o que alimenta o Excel/e-mail do n8n.
    df_final = analise.selecionar_top_oportunidades(df_categoria_completo, "Comprador", n=10)
    # Agrega TODAS as categorias do comprador por Marca antes de rankear -
    # mesma lógica do slide "Marcas - Oportunidades" do PPTX (analise.
    # agregar_marcas_por_comprador), pra não travar a oportunidade da marca
    # numa única categoria (ver analise.montar_top_marcas_por_comprador).
    df_final_marca = analise.montar_top_marcas_por_comprador(df_marca_completo, n=10)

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

    # Semana REAL da Nielsen (ex: "S31"), pro n8n montar o assunto do
    # e-mail sem precisar repassar variável entre etapas do workflow - já
    # chega pronta na linha, igual a coluna PPTX acima.
    df_final["Semana"] = semana

    # Fato em nível de SKU, filtrado pelo canal UMA vez só (não por
    # comprador) - reaproveitado no plano de ação de cada comprador abaixo.
    df_barra_grupo = df_barra[df_barra["Canal"] == canal_grupo]
    df_barra_mercado = df_barra[df_barra["Canal"] == canal_mercado]

    # Um PPTX por comprador (com e-mail mapeado), cobrindo TODAS as
    # categorias e marcas do comprador nesse canal - não só o Top 10 acima.
    compradores = [c for c in df_categoria_completo["Comprador"].unique() if c in config.EMAIL_COMPRADORES]
    for comprador in compradores:
        df_categoria_cpr = df_categoria_completo[df_categoria_completo["Comprador"] == comprador]
        df_marca_cpr = df_marca_completo[df_marca_completo["Comprador"] == comprador]

        # Mesma categoria que vira "Categoria Prioritária" no PPTX (maior
        # gap em R$) - None se o comprador não tem nenhuma oportunidade
        # (só categorias positivas) nesse canal.
        negativas_cpr = df_categoria_cpr[df_categoria_cpr["Oportunidade Calculada"] < 0]
        categoria_prioritaria = (
            negativas_cpr.loc[negativas_cpr["Oportunidade Calculada"].idxmin(), "Categoria"]
            if not negativas_cpr.empty else None
        )
        dados_sku = sku.montar_dados_sku(
            df_barra_grupo, df_barra_mercado, df_produto, comprador, categoria_prioritaria
        )

        caminho = apresentacao.gerar_para_comprador(
            df_categoria_cpr, df_marca_cpr, marcas_por_categoria, comprador, canal_label, dados_sku
        )
        print(f"  PPTX: {caminho}")

    return df_final, df_final_marca


def main():
    # 1. Leitura
    df_categoria_bruto, df_marca_bruto = tratamento.carregar_bases()
    # Nível SKU, pro plano de ação (preço vs. mercado, sortimento,
    # competitividade) - carregado uma vez só (fato_venda_nielsen_barra tem
    # ~145 mil linhas), reaproveitado pra Varejo e Atacado abaixo.
    df_produto = tratamento.carregar_produtos()
    df_barra = tratamento.carregar_barra()

    # Semana real da Nielsen (gravada pelo raspagem.py) - "?" se por algum
    # motivo a raspagem nunca rodou/gravou o status (não deve travar a
    # análise por causa disso).
    semana = estado.ler_estado(config.CAMINHO_STATUS_RASPAGEM).get("semana", "?")

    # 2. Monta o pipeline pra cada canal (as bases já trazem GTOP/Mercado de Varejo e de Atacado)
    df_final_varejo, df_final_marca_varejo = montar_canal(
        df_categoria_bruto, df_marca_bruto, df_produto, df_barra,
        "GTOP Varejo", "Mercado Varejo", "Varejo", semana
    )
    df_final_atacado, df_final_marca_atacado = montar_canal(
        df_categoria_bruto, df_marca_bruto, df_produto, df_barra,
        "GTOP Atacado", "Mercado Atacado", "Atacado", semana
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
