<script setup>
// Histórico único: os lotes de upload_lote, os mesmos lidos pelo Dashboard e pelos Registros persistidos.
import { onMounted, ref } from 'vue'
import { listarLotes } from '../services/uploads.js'

const lotes = ref([])
const carregando = ref(false)
const erro = ref('')
const data = valor => valor ? new Date(valor).toLocaleString('pt-BR') : '—'
const STATUS = { PENDENTE: 'Pendente', PROCESSANDO: 'Processando', PROCESSADO: 'Processado', ERRO: 'Erro' }

async function carregar() {
  carregando.value = true
  erro.value = ''
  try { lotes.value = await listarLotes() }
  catch (e) { erro.value = e.message }
  finally { carregando.value = false }
}
onMounted(carregar)
</script>

<template>
  <section class="page">
    <div class="page-head"><div><p class="kicker">ANÁLISES NO SERVIDOR</p><h1>Histórico de importações</h1><span>Os 50 lotes mais recentes enviados ao servidor.</span></div><button class="btn outline" :disabled="carregando" @click="carregar">Atualizar</button></div>
    <p v-if="carregando" role="status">Carregando…</p>
    <article v-else-if="erro" class="panel" role="alert"><h2>Não foi possível carregar o histórico</h2><p>{{ erro }}</p><button class="btn primary" @click="carregar">Tentar novamente</button></article>
    <article v-else-if="!lotes.length" class="panel"><h2>Nenhuma importação encontrada</h2><p>Valide uma planilha e confirme a importação no servidor para criar o primeiro lote.</p><RouterLink class="btn primary" to="/app/upload">Validar planilha</RouterLink></article>
    <article v-else class="panel">
      <div class="table-wrap"><table>
        <thead><tr><th>Lote</th><th>Arquivo</th><th>Enviado em</th><th>Linhas</th><th>Status</th><th>Ações</th></tr></thead>
        <tbody>
          <tr v-for="l in lotes" :key="l.id">
            <td>#{{ l.id }}</td>
            <td>{{ l.arquivoNome }}</td>
            <td>{{ data(l.criadoEm) }}</td>
            <td>{{ l.totalLinhas }} recebidas · {{ l.linhasValidas }} {{ l.status === 'PROCESSADO' ? 'gravadas' : 'válidas' }}</td>
            <td>{{ STATUS[l.status] || l.status }}<small v-if="l.status === 'ERRO' && l.mensagem" class="block">{{ l.mensagem }}</small></td>
            <td>
              <template v-if="l.status === 'PROCESSADO'">
                <RouterLink class="btn outline" :to="{ name: 'dashboard', query: { loteId: l.id } }">Dashboard</RouterLink>
                <RouterLink class="btn outline" :to="{ name: 'registros-servidor', query: { loteId: l.id } }">Registros</RouterLink>
              </template>
              <span v-else>—</span>
            </td>
          </tr>
        </tbody>
      </table></div>
    </article>
  </section>
</template>
