package com.cti.provedor.dto;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;

/** Um cliente gravado pelo ETL em um lote, com os contratos daquele mesmo lote. */
public record RegistroLoteResponse(
    String codigoCliente,
    String nomeCliente,
    String consultor,
    String segmento,
    String nivel,
    BigDecimal faturamentoAnual,
    String cidade,
    String uf,
    List<ContratoLote> contratos) {

  public record ContratoLote(String servico, LocalDate dataInicio, BigDecimal valor, String status) {}
}
