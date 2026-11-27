<script setup>
import { computed } from 'vue'
import { useUploadStore } from '../stores/uploadStore.js'
import { useAuthStore } from '../stores/auth.js'

const store = useUploadStore()
const auth = useAuthStore()
const podeEnviar = computed(() => !!auth.usuario && store.podeImportarNoServidor && !store.carregando && !store.enviando && !store.analiseSalva)
const lote = computed(() => store.analiseSalva?.lote)
async function importar() {
  if (podeEnviar.value) await store.enviarDados()
}
</script>

<template>
  <section class="page">
    <div class="page-head"><div><p class="kicker">ANÁLISES NO SERVIDOR</p><h1>Importação integrada</h1><span>Salve os registros validados no banco e gere a análise no servidor.</span></div></div>
    <article v-if="!store.temDados" class="panel">
      <h2>Valide uma planilha para começar</h2>
      <p class="validation-copy">Selecione o arquivo na página de validação e confira as ocorrências. Depois, continue para esta etapa. Os dados validados ficam disponíveis enquanto esta página do navegador estiver aberta.</p>
      <RouterLink class="btn primary" to="/app/upload">Selecionar e validar planilha →</RouterLink>
    </article>
    <article v-else class="panel">
      <h2>Confira o envio</h2>
      <dl><dt>Arquivo</dt><dd>{{ store.nomeArquivo }}</dd><dt>Registros encontrados</dt><dd>{{ store.totalRegistros }}</dd><dt>Registros válidos para enviar</dt><dd>{{ store.totalValidos }}</dd><dt>Registros com ocorrências, excluídos do envio</dt><dd>{{ store.totalComErro }}</dd></dl>
      <p class="validation-copy">Os registros válidos seguem para o Spring, que confere cada linha e envia as aprovadas ao Python. O Python grava clientes e contratos no PostgreSQL e calcula a análise do lote.</p>
      <p v-if="store.periodoFaturamento === 'mensal'" class="validation-copy">O faturamento mensal da planilha é convertido em anual (× 12) para a análise.</p>
      <RouterLink v-if="!store.enviando" class="btn outline" to="/app/relatorios">Revisar relatório de validação</RouterLink>
      <RouterLink v-if="!store.enviando" class="btn outline" to="/app/upload">Trocar ou validar planilha</RouterLink>
      <p v-if="store.colunasFaltantesServidor.length" class="validation-alert" role="alert">Para importar no servidor, a planilha precisa das colunas: {{ store.colunasFaltantesServidor.join(', ') }}. A validação local continua disponível no relatório.</p>
      <p v-else-if="!store.totalValidos" class="validation-alert" role="alert">Nenhum registro válido para enviar. Corrija as ocorrências e valide novamente.</p>
      <p v-if="!auth.usuario" class="validation-copy">Para importar, <RouterLink to="/login">entre na sua conta</RouterLink>. Após entrar, retorne à Importação integrada pelo menu.</p>
      <p v-if="store.erroEnvio" class="validation-alert" role="alert">{{ store.erroEnvio }}</p>
      <p v-if="store.enviando" role="status">Importando registros e gerando a análise…</p>
      <div v-if="lote" role="status">
        <p v-if="lote.status === 'PROCESSADO'">Lote {{ lote.id }} processado: {{ lote.linhasValidas }} clientes gravados no banco<template v-if="lote.linhasRejeitadasEtl">, {{ lote.linhasRejeitadasEtl }} recusados na limpeza do Python</template>.</p>
        <p v-else class="validation-alert" role="alert">Lote {{ lote.id }} com status {{ lote.status }}: {{ lote.mensagem || 'sem detalhes.' }}</p>
        <details v-if="store.analiseSalva.rejeitadas?.length">
          <summary>{{ store.analiseSalva.rejeitadas.length }} linha(s) recusada(s) pelo servidor</summary>
          <ul><li v-for="r in store.analiseSalva.rejeitadas" :key="r.linha">Linha {{ r.linha }} ({{ r.codigoCliente || 'sem código' }}): {{ r.motivos.join('; ') }}</li></ul>
        </details>
        <template v-if="lote.status === 'PROCESSADO'">
          <RouterLink class="btn primary" :to="{ name: 'dashboard', query: { loteId: lote.id } }">Abrir dashboard do lote →</RouterLink>
          <RouterLink class="btn outline" :to="{ name: 'registros-servidor', query: { loteId: lote.id } }">Consultar registros persistidos</RouterLink>
        </template>
        <RouterLink v-else class="btn outline" to="/app/historico">Ver histórico de importações</RouterLink>
      </div>
      <button v-else class="btn primary" :disabled="!podeEnviar" @click="importar">{{ store.enviando ? 'Importando…' : 'Confirmar importação no servidor' }}</button>
    </article>
  </section>
</template>
