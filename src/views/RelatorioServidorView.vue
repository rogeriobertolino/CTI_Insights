<script setup>
// Clientes e contratos que o ETL gravou no PostgreSQL para um lote (GET /api/uploads/{id}/registros).
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { listarLotes, obterRegistros } from '../services/uploads.js'
import { baixarRelatorio } from '../utils/exportarAnalise.js'

const route = useRoute()
const router = useRouter()
const lotes = ref([])
const dados = ref(null)
const carregando = ref(false)
const erro = ref('')
const busca = ref('')
let versao = 0

const processados = computed(() => lotes.value.filter(l => l.status === 'PROCESSADO'))
// Sem loteId na URL: o último lote processado.
const loteId = computed(() => route.query.loteId ? String(route.query.loteId) : String(processados.value[0]?.id ?? ''))
const moeda = v => v == null ? '—' : Number(v).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' })
const data = v => v ? v.split('-').reverse().join('/') : '—'
const servicos = r => r.contratos.map(c => c.servico).join('; ') || '—'
const filtrados = computed(() => {
  const termo = busca.value.trim().toLocaleLowerCase('pt-BR')
  const lista = dados.value?.registros ?? []
  if (!termo) return lista
  return lista.filter(r => [r.codigoCliente, r.nomeCliente, r.consultor, r.segmento, r.nivel, r.cidade, r.uf, servicos(r)]
    .join(' ').toLocaleLowerCase('pt-BR').includes(termo))
})

async function carregar() {
  const consulta = ++versao
  carregando.value = true
  erro.value = ''
  try {
    lotes.value = await listarLotes()
    if (consulta !== versao) return
    dados.value = loteId.value ? await obterRegistros(loteId.value) : null
  } catch (e) {
    if (consulta !== versao) return
    dados.value = null
    erro.value = e.message
  } finally {
    if (consulta === versao) carregando.value = false
  }
}

function escolher(evento) {
  router.replace({ query: evento.target.value ? { loteId: evento.target.value } : {} })
}

function exportar() {
  // Uma linha por contrato, para não perder valor e status quando o cliente tem vários serviços.
  const linhas = filtrados.value.flatMap(r => (r.contratos.length ? r.contratos : [null]).map(c => ({
    codigo_cliente: r.codigoCliente, nome_cliente: r.nomeCliente, consultor: r.consultor, segmento: r.segmento,
    nivel: r.nivel, faturamento_anual: r.faturamentoAnual, cidade: r.cidade ?? '', uf: r.uf ?? '',
    servico: c?.servico ?? '', data_inicio: c?.dataInicio ?? '', valor_servico: c?.valor ?? '', status_contrato: c?.status ?? '',
  })))
  baixarRelatorio(`lote-${dados.value.lote.id}-registros.csv`, linhas)
}

onMounted(carregar)
watch(() => route.query.loteId, carregar)
onBeforeUnmount(() => { ++versao })
</script>

<template>
  <section class="page">
    <div class="page-head flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
      <div><p class="kicker">ANÁLISES NO SERVIDOR</p><h1>Registros persistidos</h1><span>Clientes e contratos gravados no banco pelo lote selecionado.</span></div>
      <label class="flex flex-col gap-1 text-sm">Lote
        <select class="rounded-lg border border-slate-300 p-2" :value="loteId" :disabled="!processados.length" @change="escolher">
          <option v-for="l in processados" :key="l.id" :value="String(l.id)">#{{ l.id }} · {{ l.arquivoNome }}</option>
        </select>
      </label>
    </div>

    <p v-if="carregando" role="status">Carregando…</p>
    <article v-else-if="erro" class="panel" role="alert"><h2>Não foi possível carregar os registros</h2><p>{{ erro }}</p><button class="btn primary" @click="carregar">Tentar novamente</button></article>
    <article v-else-if="!dados" class="panel"><h2>Nenhum lote processado</h2><p>Valide uma planilha e confirme a importação no servidor para consultar os registros gravados.</p><RouterLink class="btn primary" to="/app/upload">Validar planilha</RouterLink></article>
    <template v-else>
      <div class="report-summary">
        <p>Clientes no lote<b>{{ dados.registros.length }}</b></p>
        <p>Contratos<b>{{ dados.registros.reduce((n, r) => n + r.contratos.length, 0) }}</b></p>
        <aside>● {{ dados.lote.arquivoNome }}<br><small>Lote #{{ dados.lote.id }} · {{ dados.lote.status }}</small></aside>
      </div>
      <p v-if="dados.lote.status === 'PROCESSADO' && dados.registros.length < dados.lote.linhasValidas" class="notice">
        {{ dados.lote.linhasValidas - dados.registros.length }} cliente(s) deste lote foram reenviados em um lote mais recente e aparecem lá.
      </p>
      <article class="panel report">
        <div class="filters">
          <input v-model="busca" type="search" placeholder="⌕  Buscar por código, nome, consultor, segmento, cidade ou serviço">
          <button class="btn outline" @click="busca = ''">Limpar</button>
          <button class="btn primary" :disabled="!filtrados.length" @click="exportar">↓ Exportar CSV</button>
        </div>
        <div class="table-wrap"><table>
          <thead><tr><th>Código</th><th>Cliente</th><th>Consultor</th><th>Segmento</th><th>Nível</th><th>Faturamento anual</th><th>Cidade/UF</th><th>Contratos</th></tr></thead>
          <tbody>
            <tr v-for="r in filtrados" :key="r.codigoCliente">
              <td>{{ r.codigoCliente }}</td><td>{{ r.nomeCliente }}</td><td>{{ r.consultor }}</td><td>{{ r.segmento }}</td><td>{{ r.nivel }}</td>
              <td>{{ moeda(r.faturamentoAnual) }}</td><td>{{ [r.cidade, r.uf].filter(Boolean).join(' / ') || '—' }}</td>
              <td><span v-for="c in r.contratos" :key="c.servico + c.dataInicio" class="block">{{ c.servico }} · {{ data(c.dataInicio) }} · {{ c.status }}<template v-if="c.valor != null"> · {{ moeda(c.valor) }}</template></span><span v-if="!r.contratos.length">—</span></td>
            </tr>
            <tr v-if="!filtrados.length"><td colspan="8">Nenhum registro encontrado.</td></tr>
          </tbody>
        </table></div>
      </article>
    </template>
  </section>
</template>
