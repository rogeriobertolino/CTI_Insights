import assert from 'node:assert/strict'
import { test } from 'node:test'
import { createPinia, setActivePinia } from 'pinia'
import * as XLSX from 'xlsx'
import { useUploadStore } from '../../src/stores/uploadStore.js'
import { uploadsClient } from '../../src/services/uploads.js'
import { salvarToken, limparToken } from '../../src/services/token.js'

function arquivo(linhas, nome = 'contratos.xlsx') {
  const wb=XLSX.utils.book_new()
  XLSX.utils.book_append_sheet(wb,XLSX.utils.aoa_to_sheet(linhas),'dados_importacao')
  const bytes=XLSX.write(wb,{type:'array',bookType:'xlsx'})
  return {name:nome,size:bytes.byteLength,arrayBuffer:async()=>bytes}
}
const CONTRATOS=[
  ['codigo_cliente','cliente','consultor','segmento','nivel','faturamento_mensal','servico','valor_servico','status_contrato','data_inicio'],
  ['CLI001','Tech Central 001','Gabriel Rocha','Serviços','A',1000.5,'Link Corporativo',642.29,'ATIVO','2025-08-27'],
  ['CLI002','Mercado Prime 002','Gabriel Rocha','Financeiro','B',200,'Firewall Gerenciado',5347.05,'pendente','13/06/2025'],
  ['CLI003','Farma 003','Carla Mendes','SAUDE','X',100,'Link Corporativo',10,'ATIVO','2025-02-14'],
]
function adapters(t, handler) {
  const original=uploadsClient.defaults.adapter
  salvarToken('jwt-test')
  t.after(()=>{uploadsClient.defaults.adapter=original;limparToken()})
  uploadsClient.defaults.adapter=handler
}

test('planilha de contratos segue o único caminho (ETL) com JWT e campos convertidos', async t=>{
  setActivePinia(createPinia());const store=useUploadStore()
  assert.equal(await store.importarArquivo(arquivo(CONTRATOS)),true)
  assert.deepEqual(store.colunasFaltantesServidor,[])
  let enviado, url
  adapters(t,async config=>{
    assert.equal(config.headers.get('Authorization'),'Bearer jwt-test')
    url=config.url; enviado=JSON.parse(config.data)
    return {data:{lote:{id:7,status:'PROCESSADO',linhasValidas:2,linhasRejeitadasEtl:0},rejeitadas:[]},status:201,headers:{'content-type':'application/json'},config}
  })
  assert.equal((await store.enviarDados()).lote.id,7)
  assert.equal(url,'/uploads/validadas')
  assert.deepEqual([enviado.recebidas,enviado.invalidas],[3,1])
  assert.deepEqual(enviado.linhas.map(l=>l.codigoCliente),['CLI001','CLI002'])
  const [primeira,segunda]=enviado.linhas
  assert.equal(primeira.servicosContratados,'Link Corporativo')
  assert.equal(primeira.dataContratacao,'2025-08-27')
  assert.equal(primeira.faturamentoAnual,12006)          // mensal × 12
  assert.equal(primeira.valorServico,642.29)
  assert.equal(segunda.statusContrato,'PENDENTE')
  assert.equal(segunda.dataContratacao,'2025-06-13')
  assert.equal(store.analiseSalva.lote.status,'PROCESSADO')
  assert.equal(store.enviando,false)
})

test('planilha sem as colunas do servidor não é enviada e informa o que falta', async t=>{
  setActivePinia(createPinia());const store=useUploadStore()
  assert.equal(await store.importarArquivo(arquivo([['codigo_cliente','cliente','segmento'],['1','Empresa 001','Serviços']],'base.xlsx')),true)
  assert.equal(store.podeImportarNoServidor,false)
  assert.deepEqual(store.colunasFaltantesServidor,['consultor','nivel','faturamento','servicos_contratados ou servico','data_contratacao ou data_inicio'])
  let chamadas=0
  adapters(t,async()=>{chamadas++;throw new Error('não deveria enviar')})
  assert.equal(await store.enviarDados(),null)
  assert.equal(chamadas,0)
  assert.match(store.erroEnvio,/inclua as colunas: consultor/)
})

test('falha de envio mantém dados locais e permite tentar novamente',async t=>{
  setActivePinia(createPinia());const store=useUploadStore();await store.importarArquivo(arquivo(CONTRATOS))
  adapters(t,async()=>{throw new Error('offline')})
  assert.equal(await store.enviarDados(),null)
  assert.equal(store.totalRegistros,3)
  assert.equal(store.enviando,false)
  assert.match(store.erroEnvio,/conectar/)
  assert.equal(store.analiseSalva,null)
})
