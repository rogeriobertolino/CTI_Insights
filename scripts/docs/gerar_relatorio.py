"""Gera o relatório acadêmico da atividade de validação com Pinia.

Dependência: python-docx. Execute com o Python do ambiente de documentos.
"""

from pathlib import Path

from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


OUTPUT = Path(__file__).resolve().parents[2] / "docs" / "Relatorio_Atividade_Pinia.docx"
IMAGENS = OUTPUT.parent / "imagens"


def configure(doc):
    section = doc.sections[0]
    section.page_width = Inches(8.5)
    section.page_height = Inches(11)
    section.top_margin = Inches(0.65)
    section.bottom_margin = Inches(0.65)
    section.left_margin = Inches(0.8)
    section.right_margin = Inches(0.8)
    for name in ("Normal", "Title", "Subtitle", "Heading 1", "Heading 2"):
        style = doc.styles[name]
        style.font.name = "Calibri"
        style.font.color.rgb = RGBColor(0, 0, 0)
        style.element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "Calibri")
    normal = doc.styles["Normal"]
    normal.font.size = Pt(11)
    normal.paragraph_format.line_spacing = 1.06
    normal.paragraph_format.space_after = Pt(6)
    doc.styles["Title"].font.size = Pt(23)
    doc.styles["Title"].paragraph_format.space_after = Pt(3)
    doc.styles["Subtitle"].font.size = Pt(12)
    doc.styles["Subtitle"].paragraph_format.space_after = Pt(13)
    doc.styles["Heading 1"].font.size = Pt(14)
    doc.styles["Heading 1"].font.bold = True
    doc.styles["Heading 1"].paragraph_format.space_before = Pt(13)
    doc.styles["Heading 1"].paragraph_format.space_after = Pt(6)
    doc.core_properties.title = "Validação de planilhas com Pinia"
    doc.core_properties.subject = "Atividade individual de Front End do CTI Provedor"
    doc.core_properties.author = ""
    doc.core_properties.keywords = "Vue 3, Pinia, Excel, validação"


def paragraph(doc, text, bold_start=None):
    p = doc.add_paragraph()
    if bold_start and text.startswith(bold_start):
        p.add_run(bold_start).bold = True
        p.add_run(text[len(bold_start):])
    else:
        p.add_run(text)
    return p


def table(doc, headers, rows, widths):
    t = doc.add_table(rows=1, cols=len(headers))
    t.autofit = False
    for col, width in zip(t.columns, widths):
        col.width = Inches(width)
    for cell, text in zip(t.rows[0].cells, headers):
        cell.text = text
    repeat = OxmlElement("w:tblHeader")
    t.rows[0]._tr.get_or_add_trPr().append(repeat)
    for row in rows:
        for cell, text in zip(t.add_row().cells, row):
            cell.text = text
    for index, row in enumerate(t.rows):
        tr_pr = row._tr.get_or_add_trPr()
        tr_pr.append(OxmlElement("w:cantSplit"))
        for col, cell in enumerate(row.cells):
            cell.width = Inches(widths[col])
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            tc_pr = cell._tc.get_or_add_tcPr()
            borders = OxmlElement("w:tcBorders")
            for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
                border = OxmlElement(f"w:{edge}")
                for key, value in (("val", "single"), ("sz", "5"), ("color", "D9D9D9")):
                    border.set(qn(f"w:{key}"), value)
                borders.append(border)
            tc_pr.append(borders)
            margin = OxmlElement("w:tcMar")
            for edge in ("top", "left", "bottom", "right"):
                el = OxmlElement(f"w:{edge}")
                el.set(qn("w:w"), "95")
                el.set(qn("w:type"), "dxa")
                margin.append(el)
            tc_pr.append(margin)
            shade = OxmlElement("w:shd")
            shade.set(qn("w:fill"), "E7EEF5" if index == 0 else "FFFFFF")
            tc_pr.append(shade)
            for p in cell.paragraphs:
                p.paragraph_format.space_after = Pt(0)
                p.paragraph_format.keep_with_next = index < len(t.rows) - 1
                p.paragraph_format.line_spacing = 1.03
                for r in p.runs:
                    r.font.size = Pt(10.5)
                    r.font.color.rgb = RGBColor(0, 0, 0)
                    r.bold = index == 0
    doc.add_paragraph().paragraph_format.space_after = Pt(0)
    return t


def imagem(doc, nome, legenda):
    p = doc.add_paragraph()
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(str(IMAGENS / nome), width=Inches(5.6))
    doc.add_paragraph(legenda, "Caption")


def build():
    doc = Document()
    configure(doc)
    doc.styles["Caption"].font.color.rgb = RGBColor(64, 64, 64)
    doc.add_paragraph("Validação de planilhas com Pinia", "Title")
    doc.add_paragraph("CTI Provedor – Atividade individual de Front-End", "Subtitle")
    paragraph(doc, "Nome: Rogerio Bertolino Lemos    Data: ____ / ____ / ______")
    paragraph(doc, "Repositório: https://github.com/rogeriobertolino/CTI_Insights/tree/appmod/java-upgrade-20260907222301")
    paragraph(doc,
        "O sistema lê uma planilha no navegador, valida os dados e mostra os problemas em um "
        "relatório. O fluxo é: planilha Excel → tela de upload → Pinia → tela de relatório.")
    table(doc, ["Parte", "Arquivo no projeto"], [
        ("Tela de upload", "src/views/UploadView.vue (rota /app/upload)"),
        ("Tela de relatório", "src/views/RelatoriosView.vue (rota /app/relatorios)"),
        ("Store do Pinia", "src/stores/uploadStore.js (useUploadStore)"),
        ("Regras da carteira anual", "src/utils/planilhaAnual.js"),
        ("Planilha de teste", "sample-data/exemplo-validacao-pinia.xlsx"),
    ], [1.9, 5.0])

    doc.add_paragraph("1. O que foi armazenado no state", "Heading 1")
    table(doc, ["State", "Informação"], [
        ("arquivo, nomeArquivo, nomeAba", "Arquivo escolhido, seu nome e a aba lida."),
        ("cabecalhos", "Nomes das colunas reconhecidas."),
        ("registros", "Linhas lidas, no formato { linha, dados }, com o número real da linha no Excel."),
        ("dadosOriginais, dadosTratados", "Valores como vieram e a versão padronizada usada na prévia."),
        ("erros", "Cada ocorrência: linha, campo, tipo, descrição, valor original e, em alguns casos, sugestão."),
        ("avisos", "Ajustes da carteira anual que não invalidam a linha."),
        ("carregando, erroArquivo", "Situação da leitura e mensagem quando o arquivo é recusado."),
        ("validadoEm, dataUpload", "Momento da validação e da leitura do arquivo."),
        ("filtroSegmento, periodoFaturamento", "Filtro da prévia e período do faturamento."),
        ("enviando, erroEnvio, analiseSalva", "Situação do envio ao servidor, etapa posterior à validação."),
    ], [2.4, 4.5])
    paragraph(doc,
        "O armazenamento é temporário: fica na memória e não usa localStorage. Recarregar a página "
        "ou clicar em Limpar apaga a análise. A validação não envia dados nem altera o arquivo.")

    doc.add_paragraph("2. Getters criados e o que calculam", "Heading 1")
    table(doc, ["Getter", "Cálculo"], [
        ("totalRegistros, totalLinhas", "Quantidade de registros, sem as linhas totalmente vazias."),
        ("totalColunas, temDados", "Quantidade de colunas e se há dados carregados."),
        ("totalErros", "Total de ocorrências encontradas."),
        ("totalComErro", "Linhas distintas com pelo menos um erro."),
        ("totalValidos, totalValidas", "Total de registros menos os registros com erro."),
        ("percentualValidos", "Percentual de registros válidos."),
        ("errosPorTipo", "Quantidade de cada tipo de erro."),
        ("registrosValidos, linhasValidas, linhasComErro, clientesValidos", "Listas de registros separadas pelo resultado da validação."),
        ("segmentos, clientesFiltrados, resumoPorSegmento", "Segmentos existentes, clientes do segmento filtrado e contagem por segmento."),
        ("totalClientes, clientesNivelA", "Total de clientes e quantos são de nível A."),
        ("totalFaturamento, quantidadeComFaturamento, faturamentoMedio", "Soma, quantidade informada e média do faturamento dos registros válidos."),
        ("colunasFaltantesServidor, podeImportarNoServidor", "Colunas que faltam para o servidor e se a importação é possível."),
        ("erro", "Mensagem de erro do arquivo, a mesma de erroArquivo."),
    ], [2.6, 4.3])
    paragraph(doc,
        "Uma linha pode ter vários problemas. Por isso totalErros pode ser maior que totalComErro.")

    doc.add_paragraph("3. Actions implementadas", "Heading 1")
    table(doc, ["Action", "O que executa"], [
        ("selecionarArquivo", "Limpa a análise anterior e guarda o arquivo escolhido."),
        ("validarArquivo", "Confere extensão, arquivo vazio e limite de 5 MB."),
        ("processarPlanilha, lerArquivo", "Iniciam a leitura chamando importarArquivo."),
        ("importarArquivo", "Lê a planilha com a biblioteca SheetJS, reconhece os cabeçalhos, preenche o state e chama validarDados."),
        ("validarDados", "Aplica as validações e refaz a lista de erros, sem acumular os antigos."),
        ("tratarLinha, tratarDados", "Geram a versão padronizada e associam os erros a cada linha."),
        ("limpar", "Cancela uma leitura em andamento e restaura o state inicial."),
        ("prepararPedidoEtl, enviarDados", "Montam e enviam somente os registros válidos ao servidor."),
    ], [2.4, 4.5])

    doc.add_paragraph("4. Validações realizadas", "Heading 1")
    table(doc, ["Validação", "Regra"], [
        ("Campos vazios", "codigo, nome e email são obrigatórios no cadastro simples. Nos formatos comercial, de contratos e anual, a lista segue as colunas de cada formato."),
        ("Espaços desnecessários", "Espaços no início ou no fim, repetidos, tabulações e quebras de linha."),
        ("Registros duplicados", "Código repetido, ignorando maiúsculas e espaços extras. Todas as linhas repetidas são marcadas; na carteira anual, a primeira é mantida."),
        ("E-mails inválidos", "Falta ou repetição de @, domínio inválido, espaços, pontos consecutivos e tamanho. Aplicada no cadastro simples e, quando há coluna de e-mail, no comercial e no de contratos."),
        ("Dados fora do padrão", "Caracteres de código e nome, status (Ativo, Inativo ou Pendente), nível (A, B ou C), faturamento, valor do serviço, status do contrato, datas e, na carteira anual, segmento, UF e tamanho dos textos."),
        ("Textos para padronizar", "Nome todo em maiúsculas ou minúsculas; e-mail, status e nível com caixa incorreta. O sistema sugere a correção."),
        ("Arquivo", "Aceita .xlsx, .xls e .csv de até 5 MB, 10.000 registros e 100 colunas. Recusa arquivo corrompido ou sem registros e cabeçalho ausente, vazio ou repetido."),
    ], [1.8, 5.1])
    paragraph(doc,
        "Nos formatos de contratos e de carteira anual, espaços e diferenças de maiúsculas em nome "
        "e nível não invalidam a linha, pois são corrigidos no tratamento dos dados.")

    doc.add_paragraph("5. Como os resultados são apresentados", "Heading 1")
    paragraph(doc,
        "Na tela de upload, o usuário escolhe ou arrasta a planilha e clica em Processar e conferir "
        "prévia. Depois abre o relatório, que mostra nome do arquivo, aba, data da validação, "
        "total de registros, válidos, com erro e total de ocorrências.")
    paragraph(doc,
        "O relatório traz ainda a quantidade de cada tipo de erro e uma tabela com linha do Excel, "
        "campo, valor original, descrição e sugestão. É possível buscar, filtrar por tipo, paginar "
        "e validar novamente. No final, os registros originais aparecem como Válido ou Com erro.")
    paragraph(doc, "Resultado do teste com a planilha exemplo-validacao-pinia.xlsx, que tem dados fictícios e erros propositais:")
    table(doc, ["Validação realizada", "Quantidade"], [
        ("Campos obrigatórios vazios", "2"),
        ("Espaços desnecessários", "1"),
        ("Códigos duplicados", "2"),
        ("E-mails inválidos", "2"),
        ("Dados fora do padrão", "3"),
        ("Textos para padronizar", "4"),
        ("Total de ocorrências", "14"),
        ("Total de registros", "16"),
        ("Registros válidos", "4"),
        ("Registros com erro", "12"),
    ], [3.2, 1.4])
    imagem(doc, "pinia-upload.png", "Figura 1 – Tela de upload com a planilha selecionada")
    imagem(doc, "pinia-relatorio-resumo.png", "Figura 2 – Resumo do relatório de validação")
    imagem(doc, "pinia-relatorio-erros.png", "Figura 3 – Detalhamento com linha, campo e descrição (trecho)")
    doc.save(OUTPUT)
    print(OUTPUT)


if __name__ == "__main__":
    build()
